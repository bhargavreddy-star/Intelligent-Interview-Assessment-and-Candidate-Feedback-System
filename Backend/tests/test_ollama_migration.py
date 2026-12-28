"""Offline mocked unit tests and optional live smoke test for Ollama migration.

Run from project root:
    python -m unittest discover -s Backend/tests -v

Optional live Ollama smoke test (after creating ai-interview-assistant):
    set RUN_LIVE_OLLAMA_TESTS=1
    python -m unittest discover -s Backend/tests -v
"""

from __future__ import annotations

import io
import json
import os
import socket
import sys
import types
import unittest
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


class _InMemoryCollection:
    """Minimal in-memory MongoDB collection stub for isolated service tests."""

    def __init__(self, docs=None):
        self.docs = list(docs or [])
        self._next_id = 1

    @staticmethod
    def _matches(doc, query):
        for key, val in (query or {}).items():
            doc_val = doc.get(key)
            if key == "_id":
                if str(doc_val) != str(val):
                    return False
            elif doc_val != val:
                return False
        return True

    def find_one(self, query=None, *_args, **_kwargs):
        for doc in self.docs:
            if self._matches(doc, query):
                return doc
        return None

    def insert_one(self, doc):
        inserted = dict(doc)
        if "_id" not in inserted:
            inserted["_id"] = f"{self._next_id:024x}"
            self._next_id += 1
        self.docs.append(inserted)
        return SimpleNamespace(inserted_id=inserted["_id"])

    def update_one(self, query, update):
        for doc in self.docs:
            if self._matches(doc, query):
                for k, v in update.get("$set", {}).items():
                    doc[k] = v
                return SimpleNamespace(matched_count=1, modified_count=1)
        return SimpleNamespace(matched_count=0, modified_count=0)


class _FakeDatabase:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        if name not in self.collections:
            self.collections[name] = _InMemoryCollection()
        return self.collections[name]


class _FakeHTTPResponse:
    def __init__(self, body: str):
        self._body = body.encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False


def _patch_sys_modules_keys(overrides: dict[str, types.ModuleType]):
    import contextlib

    @contextlib.contextmanager
    def _manager():
        sentinel = object()
        saved = {key: sys.modules.get(key, sentinel) for key in overrides}
        sys.modules.update(overrides)
        try:
            yield
        finally:
            for key, prev in saved.items():
                if prev is sentinel:
                    sys.modules.pop(key, None)
                else:
                    sys.modules[key] = prev

    return _manager()


def _import_with_stub_db():
    """Import AI-dependent services with an in-memory database stub."""
    fake_db = _FakeDatabase()
    fake_db_mod = types.ModuleType("database.db")
    fake_db_mod.db = fake_db
    fake_pkg = types.ModuleType("database")
    fake_pkg.db = fake_db_mod

    with _patch_sys_modules_keys({"database": fake_pkg, "database.db": fake_db_mod}):
        for mod_name in (
            "services.ollama_service",
            "services.ai_validation",
            "services.ai_service",
            "services.gemini_service",
            "services.interview_service",
            "services.question_bank_service",
            "services.assessment_generation_service",
            "services.course_service",
            "services.topic_assessment_service",
            "routers.ai_router",
        ):
            sys.modules.pop(mod_name, None)

        import routers.ai_router as ai_router
        import services.ai_service as ai_service
        import services.assessment_generation_service as assessment_generation_service
        import services.course_service as course_service
        import services.gemini_service as gemini_service
        import services.interview_service as interview_service
        import services.ollama_service as ollama_service
        import services.topic_assessment_service as topic_assessment_service

    return {
        "db": fake_db,
        "ollama_service": ollama_service,
        "ai_service": ai_service,
        "gemini_service": gemini_service,
        "interview_service": interview_service,
        "assessment_generation_service": assessment_generation_service,
        "course_service": course_service,
        "topic_assessment_service": topic_assessment_service,
        "ai_router": ai_router,
    }


class TestOllamaProvider(unittest.TestCase):
    def setUp(self):
        self.mods = _import_with_stub_db()
        self.ollama_service = self.mods["ollama_service"]
        self.ai_service = self.mods["ai_service"]
        self.gemini_service = self.mods["gemini_service"]

    def test_no_groq_dependency_loaded(self):
        for mod_path in (
            BACKEND_DIR / "services" / "ollama_service.py",
            BACKEND_DIR / "services" / "ai_service.py",
            BACKEND_DIR / "services" / "gemini_service.py",
        ):
            text = mod_path.read_text(encoding="utf-8").lower()
            self.assertNotIn("import groq", text)
            self.assertNotIn("from groq", text)

    def test_empty_prompt_rejected(self):
        self.assertEqual(self.ai_service.ask_gemini("   "), "AI Error: Empty prompt")
        self.assertEqual(self.gemini_service.ask_gemini(""), "AI Error: Empty prompt")

    def test_env_configuration_and_chat_payload(self):
        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["url"] = req.full_url
            captured["timeout"] = timeout
            captured["payload"] = json.loads(req.data.decode("utf-8"))
            return _FakeHTTPResponse(json.dumps({"message": {"content": "HTML is HyperText Markup Language."}}))

        with patch.dict(
            os.environ,
            {
                "OLLAMA_BASE_URL": "http://127.0.0.1:11434/",
                "OLLAMA_MODEL": "ai-interview-assistant",
                "OLLAMA_TIMEOUT_SECONDS": "90",
            },
            clear=False,
        ), patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = self.ai_service.ask_gemini("What is HTML?")

        self.assertEqual(res, "HTML is HyperText Markup Language.")
        self.assertEqual(captured["url"], "http://127.0.0.1:11434/api/chat")
        self.assertEqual(captured["timeout"], 90.0)
        self.assertEqual(captured["payload"]["model"], "ai-interview-assistant")
        self.assertFalse(captured["payload"]["stream"])
        self.assertEqual(captured["payload"]["options"]["temperature"], 0.4)
        self.assertEqual(captured["payload"]["options"]["num_predict"], 5000)

    def test_gemini_service_uses_router_parameters(self):
        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["payload"] = json.loads(req.data.decode("utf-8"))
            return _FakeHTTPResponse(json.dumps({"message": {"content": "OK"}}))

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = self.mods["ai_router"].test_ai()

        self.assertEqual(res, {"response": "OK"})
        self.assertEqual(captured["payload"]["options"]["temperature"], 0.7)
        self.assertEqual(captured["payload"]["options"]["num_predict"], 1000)

    def test_timeout_handling(self):
        with patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            res = self.ollama_service.generate_chat_response("Ping", timeout=5)
        self.assertTrue(res.startswith("AI Error:"))
        self.assertIn("timed out", res)

    def test_urlerror_timeout_and_connection_refused(self):
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError(socket.timeout("timed out"))):
            res_timeout = self.ollama_service.generate_chat_response("Ping", timeout=3)
        self.assertTrue(res_timeout.startswith("AI Error:"))
        self.assertIn("timed out", res_timeout)

        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError(ConnectionRefusedError("refused"))):
            res_offline = self.ollama_service.generate_chat_response("Ping")
        self.assertTrue(res_offline.startswith("AI Error:"))
        self.assertIn("Unable to connect to Ollama", res_offline)

    def test_http_404_missing_model(self):
        err = urllib.error.HTTPError(
            url="http://localhost:11434/api/chat",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=io.BytesIO(b'{"error":"model \'ai-interview-assistant\' not found"}'),
        )
        with patch("urllib.request.urlopen", side_effect=err):
            res = self.ollama_service.generate_chat_response("Ping")
        self.assertTrue(res.startswith("AI Error:"))
        self.assertIn("404", res)

    def test_malformed_and_empty_ollama_payloads(self):
        with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse("not-json")):
            res_bad_json = self.ollama_service.generate_chat_response("Ping")
        self.assertTrue(res_bad_json.startswith("AI Error:"))

        with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(json.dumps({"message": {"content": "   "}}))):
            res_empty = self.ollama_service.generate_chat_response("Ping")
        self.assertTrue(res_empty.startswith("AI Error:"))

    def test_health_check_model_detection(self):
        tags_body = json.dumps({"models": [{"name": "ai-interview-assistant"}, {"name": "mistral:latest"}]})
        with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(tags_body)):
            health = self.ollama_service.check_ollama_health()
        self.assertTrue(health["ok"])
        self.assertTrue(health["model_available"])


def _build_valid_course():
    return [
        {
            "id": m,
            "title": f"Module {m}",
            "description": f"Module {m} description",
            "topics": [
                {
                    "id": m * 100 + t,
                    "title": f"Topic {m}.{t}",
                    "description": f"Topic {m}.{t} description",
                    "content": "Detailed explanation of the topic.",
                    "examples": ["Example 1", "Example 2"],
                    "notes": ["Note 1", "Note 2", "Note 3"],
                    "quiz": [
                        {
                            "question": f"Q{q}",
                            "options": ["A", "B", "C", "D"],
                            "correctAnswer": q % 4,
                        }
                        for q in range(1, 4)
                    ],
                }
                for t in range(1, 4)
            ],
        }
        for m in range(1, 4)
    ]


class TestBackendFeatureContracts(unittest.TestCase):
    def setUp(self):
        self.mods = _import_with_stub_db()
        self.db = self.mods["db"]

    def test_interview_start_and_submit_answer_contract(self):
        interview_svc = self.mods["interview_service"]
        self.db["career_details"].insert_one({"user_email": "dev@example.com", "job_role": "Backend Developer"})
        self.db["assessments"].insert_one({"user_email": "dev@example.com", "level": "Intermediate"})

        with patch.object(
            interview_svc,
            "ask_gemini",
            return_value=json.dumps({"question": "What is a Python tuple?"}),
        ):
            start_res = interview_svc.start_interview(SimpleNamespace(user_email="dev@example.com"))

        self.assertTrue(start_res["success"])
        self.assertEqual(start_res["role"], "Backend Developer")
        self.assertEqual(start_res["level"], "Intermediate")
        self.assertEqual(start_res["question"], "What is a Python tuple?")

        eval_payload = {
            "overall": 9,
            "technical": 90,
            "communication": 88,
            "confidence": 86,
            "problem_solving": 85,
            "feedback": "Accurate explanation.",
            "strengths": ["s1", "s2", "s3"],
            "weaknesses": ["w1", "w2", "w3"],
            "recommendation": "Advance",
            "next_steps": ["n1", "n2", "n3"],
        }

        # Complete interview on 1st/last question by forcing total_questions=1 in stubbed doc
        doc = self.db["interviews"].docs[0]
        doc["total_questions"] = 1
        doc["started_at"] = datetime.utcnow() - timedelta(seconds=30)

        with patch.object(interview_svc, "ask_gemini", return_value=json.dumps(eval_payload)):
            # Patch ObjectId lookup by passing existing 24-hex id string
            ans_res = interview_svc.submit_answer(
                SimpleNamespace(interview_id=start_res["interview_id"], answer="Tuples are immutable sequences.")
            )

        self.assertTrue(ans_res["success"])
        self.assertTrue(ans_res["completed"])
        self.assertEqual(ans_res["overall_score"], 9)
        self.assertEqual(ans_res["technical_score"], 90)
        self.assertEqual(len(ans_res["strengths"]), 3)

    def test_interview_next_question_and_invalid_json_handling(self):
        interview_svc = self.mods["interview_service"]
        self.db["career_details"].insert_one({"user_email": "dev2@example.com", "job_role": "Backend Developer"})
        self.db["assessments"].insert_one({"user_email": "dev2@example.com", "level": "Beginner"})

        with patch.object(
            interview_svc,
            "ask_gemini",
            return_value=json.dumps({"question": "What is a REST API?"}),
        ):
            start_res = interview_svc.start_interview(SimpleNamespace(user_email="dev2@example.com"))
        doc = self.db["interviews"].docs[-1]
        doc["total_questions"] = 2

        eval_payload = {
            "overall": 7,
            "technical": 72,
            "communication": 75,
            "confidence": 70,
            "problem_solving": 68,
            "feedback": "Good overview.",
            "strengths": ["s1", "s2", "s3"],
            "weaknesses": ["w1", "w2", "w3"],
            "recommendation": "Practice status codes",
            "next_steps": ["n1", "n2", "n3"],
        }
        with patch.object(
            interview_svc,
            "ask_gemini",
            side_effect=[
                json.dumps(eval_payload),
                json.dumps({"question": "How do 401 and 403 status codes differ?"}),
            ],
        ):
            next_res = interview_svc.submit_answer(
                SimpleNamespace(interview_id=start_res["interview_id"], answer="An HTTP API using JSON.")
            )

        self.assertTrue(next_res["success"])
        self.assertFalse(next_res["completed"])
        self.assertEqual(next_res["question_number"], 2)
        self.assertEqual(next_res["question"], "How do 401 and 403 status codes differ?")

        with patch.object(interview_svc, "ask_gemini", return_value="not valid json"):
            bad_res = interview_svc.submit_answer(
                SimpleNamespace(interview_id=start_res["interview_id"], answer="Some reply.")
            )
        self.assertFalse(bad_res["success"])
        self.assertEqual(bad_res["message"], "AI returned invalid JSON.")

    def test_assessment_generation_contract(self):
        svc = self.mods["assessment_generation_service"]
        tech_b1 = [
            {"question": f"Tech {i}", "options": ["A", "B", "C", "D"], "correctAnswerIndex": 1, "category": "Technical"}
            for i in range(2)
        ]
        tech_b2 = [
            {"question": f"Tech {i}", "options": ["A", "B", "C", "D"], "correctAnswerIndex": 3, "category": "Technical"}
            for i in range(2, 4)
        ]
        apt_b3 = [
            {"question": f"Apt {i}", "options": ["A", "B", "C", "D"], "correctAnswerIndex": 2, "category": "Aptitude"}
            for i in range(3)
        ]
        comm_b4 = [
            {"question": f"Comm {i}", "options": ["A", "B", "C", "D"], "correctAnswerIndex": 0, "category": "Communication"}
            for i in range(3)
        ]
        with patch.object(
            svc,
            "ask_gemini",
            side_effect=[json.dumps(tech_b1), json.dumps(tech_b2), json.dumps(apt_b3), json.dumps(comm_b4)],
        ):
            res = svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="FastAPI")
            )
        self.assertTrue(res["success"])
        self.assertEqual(len(res["questions"]), 10)
        for q in res["questions"]:
            self.assertEqual(set(q.keys()), {"question", "options", "answer", "category"})
            self.assertIn(q["answer"], q["options"])

    def test_course_and_topic_content_contracts(self):
        svc = self.mods["course_service"]
        sample_course = _build_valid_course()
        with patch.object(svc, "ask_gemini", return_value=f"```json\n{json.dumps(sample_course)}\n```"):
            course_res = svc.generate_course(SimpleNamespace(user_email="u@example.com", role="Backend Developer"))
        self.assertTrue(course_res["success"])
        self.assertEqual(len(course_res["modules"]), 3)

        sample_topic = {
            "title": "JWT",
            "content": "Signed tokens",
            "notes": ["n1"],
            "examples": ["e1"],
            "quiz": [{"question": "Which token is signed?", "options": ["Opt A", "Opt B", "Opt C", "Opt D"], "correctAnswerIndex": 0}],
        }
        with patch.object(svc, "ask_gemini", return_value=json.dumps(sample_topic)):
            topic_res = svc.generate_topic_content(SimpleNamespace(topic="JWT"))
        self.assertTrue(topic_res["success"])
        self.assertEqual(topic_res["data"]["title"], "JWT")
        self.assertEqual(topic_res["data"]["quiz"][0]["correctAnswer"], "Opt A")
        self.assertNotIn("correctAnswerIndex", topic_res["data"]["quiz"][0])

    def test_topic_assessment_weak_areas_and_error_propagation(self):
        svc = self.mods["topic_assessment_service"]
        with patch.object(
            svc,
            "ask_gemini",
            return_value=json.dumps({"weak_areas": ["LEFT JOIN NULL behavior", "Composite indexes"]}),
        ):
            fail_res = svc.submit_topic_assessment(
                SimpleNamespace(user_email="u@example.com", topic="SQL Joins", score=4)
            )
        self.assertTrue(fail_res["success"])
        self.assertEqual(fail_res["status"], "Fail")
        self.assertEqual(fail_res["weak_areas"], ["LEFT JOIN NULL behavior", "Composite indexes"])

        with patch.object(svc, "ask_gemini", return_value="AI Error: Unable to connect to Ollama"):
            err_res = svc.submit_topic_assessment(
                SimpleNamespace(user_email="u@example.com", topic="Caching", score=3)
            )
        self.assertFalse(err_res["success"])
        self.assertTrue(err_res["message"].startswith("AI Error:"))


@unittest.skipUnless(
    os.getenv("RUN_LIVE_OLLAMA_TESTS") == "1",
    "Set RUN_LIVE_OLLAMA_TESTS=1 after creating ai-interview-assistant to run live inference tests.",
)
class TestLiveOllamaIntegration(unittest.TestCase):
    def test_live_model_available_and_generates(self):
        mods = _import_with_stub_db()
        health = mods["ollama_service"].check_ollama_health()
        self.assertTrue(health["ok"], f"Ollama unreachable: {health}")
        self.assertTrue(health["model_available"], f"Configured model missing: {health}")
        reply = mods["gemini_service"].ask_gemini("Reply with the exact word OK.")
        self.assertFalse(reply.startswith("AI Error"), reply)


if __name__ == "__main__":
    unittest.main()
