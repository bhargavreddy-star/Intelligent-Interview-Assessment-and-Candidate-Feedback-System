"""Unit tests for task-specific Ollama schemas, Python range validation, retries, and live 7-task smoke checks.

Run offline unit tests from project root:
    python -m unittest discover -s Backend/tests -v

Run live 7-task verification against local Ollama (ai-interview-assistant):
    set RUN_LIVE_OLLAMA_TESTS=1
    python -m unittest Backend/tests/test_ai_validation_and_tasks.py -v
"""

from __future__ import annotations

import json
import os
import sys
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


class _InMemoryCollection:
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

    def update_one(self, query, update, upsert=False):
        for doc in self.docs:
            if self._matches(doc, query):
                for k, v in update.get("$set", {}).items():
                    doc[k] = v
                for k, v in update.get("$inc", {}).items():
                    doc[k] = doc.get(k, 0) + v
                return SimpleNamespace(matched_count=1, modified_count=1, upserted_id=None)
        if upsert:
            new_doc = {}
            for k, v in (query or {}).items():
                if not str(k).startswith("$") and not isinstance(v, dict):
                    new_doc[k] = v
            for k, v in update.get("$set", {}).items():
                new_doc[k] = v
            for k, v in update.get("$inc", {}).items():
                new_doc[k] = new_doc.get(k, 0) + v
            inserted = self.insert_one(new_doc)
            return SimpleNamespace(matched_count=0, modified_count=0, upserted_id=inserted.inserted_id)
        return SimpleNamespace(matched_count=0, modified_count=0, upserted_id=None)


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


def _import_services():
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
        ):
            sys.modules.pop(mod_name, None)

        import services.ai_service as ai_service
        import services.ai_validation as ai_validation
        import services.assessment_generation_service as assessment_generation_service
        import services.course_service as course_service
        import services.gemini_service as gemini_service
        import services.interview_service as interview_service
        import services.ollama_service as ollama_service
        import services.topic_assessment_service as topic_assessment_service

    return {
        "db": fake_db,
        "ollama_service": ollama_service,
        "ai_validation": ai_validation,
        "ai_service": ai_service,
        "gemini_service": gemini_service,
        "interview_service": interview_service,
        "assessment_generation_service": assessment_generation_service,
        "course_service": course_service,
        "topic_assessment_service": topic_assessment_service,
    }


def _valid_eval(overall=8):
    return {
        "overall": overall,
        "technical": 82,
        "communication": 85,
        "confidence": 80,
        "problem_solving": 78,
        "feedback": "Solid technical explanation.",
        "strengths": ["s1", "s2", "s3"],
        "weaknesses": ["w1", "w2", "w3"],
        "recommendation": "Continue practicing edge cases.",
        "next_steps": ["n1", "n2", "n3"],
    }


def _valid_assessment():
    return [
        {
            "question": f"Q{i}",
            "options": ["A", "B", "C", "D"],
            "answer": "B",
            "category": "Technical" if i < 4 else ("Aptitude" if i < 7 else "Communication"),
        }
        for i in range(10)
    ]


def _valid_assessment_batches():
    all_q = _valid_assessment()
    # Batch 1: 2 Technical (0,1), 2 Aptitude (4,5), 1 Communication (7)
    batch1 = [all_q[0], all_q[1], all_q[4], all_q[5], all_q[7]]
    # Batch 2: 2 Technical (2,3), 1 Aptitude (6), 2 Communication (8,9)
    batch2 = [all_q[2], all_q[3], all_q[6], all_q[8], all_q[9]]
    return batch1, batch2


def _valid_adaptive_indexed_batches():
    def _make_item(q_text, category, ans_idx):
        return {
            "question": q_text,
            "options": [f"{q_text} opt {j}" for j in range(4)],
            "correctAnswerIndex": ans_idx,
            "category": category,
        }

    tech_b1 = [_make_item("Tech question zero", "Technical", 0), _make_item("Tech question one", "Technical", 1)]
    tech_b2 = [_make_item("Tech question two", "Technical", 2), _make_item("Tech question three", "Technical", 3)]
    apt_b3 = [
        _make_item("Aptitude question zero", "Aptitude", 1),
        _make_item("Aptitude question one", "Aptitude", 2),
        _make_item("Aptitude question two", "Aptitude", 0),
    ]
    comm_b4 = [
        _make_item("Communication question zero", "Communication", 3),
        _make_item("Communication question one", "Communication", 1),
        _make_item("Communication question two", "Communication", 2),
    ]
    return tech_b1, tech_b2, apt_b3, comm_b4


def _valid_course():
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
                            "options": ["Opt A", "Opt B", "Opt C", "Opt D"],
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


def _valid_topic_content():
    return {
        "title": "JWT Authentication",
        "content": "JWT carries signed claims between client and server.",
        "notes": ["Verify signature", "Use short expiry"],
        "examples": ["Authorization: Bearer <token>"],
        "quiz": [
            {
                "question": "Which part holds claims?",
                "options": ["Header", "Payload", "Signature", "Footer"],
                "correctAnswer": "Payload",
            }
        ],
    }


def _valid_indexed_topic_content():
    return {
        "title": "JWT Authentication",
        "content": "JWT carries signed claims between client and server.",
        "notes": ["Verify signature", "Use short expiry"],
        "examples": ["Authorization: Bearer <token>"],
        "quiz": [
            {
                "question": "Which part holds claims?",
                "options": ["Header", "Payload", "Signature", "Footer"],
                "correctAnswerIndex": 1,
            }
        ],
    }


class TestOllamaSchemaAndOptions(unittest.TestCase):
    def setUp(self):
        self.mods = _import_services()

    def test_ollama_payload_includes_format_and_num_ctx_when_provided(self):
        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["payload"] = json.loads(req.data.decode("utf-8"))
            return _FakeHTTPResponse(json.dumps({"message": {"content": json.dumps(_valid_eval(7))}}))

        schema = self.mods["ai_validation"].INTERVIEW_EVAL_SCHEMA
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = self.mods["ai_service"].ask_gemini(
                "Evaluate",
                temperature=0,
                max_tokens=400,
                num_ctx=4096,
                response_format=schema,
            )

        self.assertFalse(res.startswith("AI Error"))
        self.assertEqual(captured["payload"]["format"], schema)
        self.assertEqual(captured["payload"]["options"]["temperature"], 0)
        self.assertEqual(captured["payload"]["options"]["num_ctx"], 4096)
        self.assertEqual(captured["payload"]["options"]["num_predict"], 400)


class TestIndependentPythonValidationAndRetries(unittest.TestCase):
    def setUp(self):
        self.mods = _import_services()
        self.db = self.mods["db"]
        self.val = self.mods["ai_validation"]

    def _seed_interview(self, total_questions=1):
        self.db["career_details"].insert_one({"user_email": "dev@example.com", "job_role": "Backend Developer"})
        self.db["assessments"].insert_one({"user_email": "dev@example.com", "level": "Intermediate"})
        interview_svc = self.mods["interview_service"]
        with patch.object(
            interview_svc,
            "ask_gemini",
            return_value=json.dumps({"question": "What is a Python generator?"}),
        ):
            start_res = interview_svc.start_interview(SimpleNamespace(user_email="dev@example.com"))
        doc = self.db["interviews"].docs[-1]
        doc["total_questions"] = total_questions
        doc["started_at"] = datetime.utcnow() - timedelta(seconds=20)
        return start_res["interview_id"], doc

    def test_interview_eval_rejects_overall_30_retries_once_and_never_clamps_or_divides(self):
        interview_svc = self.mods["interview_service"]
        interview_id, doc = self._seed_interview(total_questions=1)

        # Attempt 1 returns overall: 30, attempt 2 returns valid overall: 7
        with patch.object(
            interview_svc,
            "ask_gemini",
            side_effect=[json.dumps(_valid_eval(overall=30)), json.dumps(_valid_eval(overall=7))],
        ) as mocked_ask:
            res = interview_svc.submit_answer(
                SimpleNamespace(interview_id=interview_id, answer="Generators yield lazily.")
            )

        self.assertEqual(mocked_ask.call_count, 2)
        self.assertTrue(res["success"])
        self.assertEqual(res["overall_score"], 7)

        # Verify task-specific generation settings and schema were sent
        _, kwargs = mocked_ask.call_args_list[0]
        self.assertEqual(kwargs["temperature"], 0)
        self.assertEqual(kwargs["max_tokens"], 400)
        self.assertEqual(kwargs["num_ctx"], 4096)
        self.assertEqual(kwargs["response_format"], self.val.INTERVIEW_EVAL_SCHEMA)

    def test_interview_eval_fails_without_clamping_when_retry_also_out_of_range(self):
        interview_svc = self.mods["interview_service"]
        interview_id, doc = self._seed_interview(total_questions=1)

        with patch.object(
            interview_svc,
            "ask_gemini",
            side_effect=[json.dumps(_valid_eval(overall=30)), json.dumps(_valid_eval(overall=30))],
        ) as mocked_ask:
            res = interview_svc.submit_answer(
                SimpleNamespace(interview_id=interview_id, answer="Generators yield lazily.")
            )

        self.assertEqual(mocked_ask.call_count, 2)
        self.assertFalse(res["success"])
        self.assertIn("overall", res["message"])
        # Ensure invalid score was NOT saved/clamped/divided into MongoDB
        self.assertEqual(doc["overall_score"], 0)
        self.assertEqual(doc["status"], "started")

    def test_interview_eval_python_validator_checks_all_bounds_and_lengths(self):
        self.assertIsNone(self.val.validate_interview_eval(_valid_eval(0)))
        self.assertIsNone(self.val.validate_interview_eval(_valid_eval(10)))

        for bad_overall in (-1, 11, 30, True, False, float("nan"), "8"):
            bad = _valid_eval()
            bad["overall"] = bad_overall
            self.assertIsNotNone(self.val.validate_interview_eval(bad))

        for field in ("technical", "communication", "confidence", "problem_solving"):
            for bad_val in (-1, 101, True, None):
                bad = _valid_eval()
                bad[field] = bad_val
                self.assertIsNotNone(self.val.validate_interview_eval(bad))

        for arr_field in ("strengths", "weaknesses", "next_steps"):
            bad = _valid_eval()
            bad[arr_field] = ["only one", "two"]
            self.assertIsNotNone(self.val.validate_interview_eval(bad))

            bad_empty = _valid_eval()
            bad_empty[arr_field] = ["a", "  ", "c"]
            self.assertIsNotNone(self.val.validate_interview_eval(bad_empty))

    def test_assessment_generate_uses_adaptive_2_2_3_3_batches_and_settings(self):
        svc = self.mods["assessment_generation_service"]
        tech_b1, tech_b2, apt_b3, comm_b4 = _valid_adaptive_indexed_batches()

        with patch.object(
            svc,
            "ask_gemini",
            side_effect=[json.dumps(tech_b1), json.dumps(tech_b2), json.dumps(apt_b3), json.dumps(comm_b4)],
        ) as mocked_ask:
            res = svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="Python")
            )

        self.assertEqual(mocked_ask.call_count, 4)
        self.assertTrue(res["success"])
        self.assertEqual(len(res["questions"]), 10)
        for q in res["questions"]:
            self.assertEqual(set(q.keys()), {"question", "options", "answer", "category"})
            self.assertNotIn("correctAnswerIndex", q)
            self.assertIn(q["answer"], q["options"])

        # Verify adaptive schemas & experimental settings (num_ctx=4096, temp=0.1, top_p=0.9, 650/650/900/900)
        expected_budgets = [650, 650, 900, 900]
        expected_schemas = [
            self.val.ASSESSMENT_BATCH_2_SCHEMA,
            self.val.ASSESSMENT_BATCH_2_SCHEMA,
            self.val.ASSESSMENT_BATCH_3_SCHEMA,
            self.val.ASSESSMENT_BATCH_3_SCHEMA,
        ]
        for call_idx, call in enumerate(mocked_ask.call_args_list):
            _, kwargs = call
            self.assertEqual(kwargs["num_ctx"], 4096)
            self.assertEqual(kwargs["temperature"], 0.1)
            self.assertEqual(kwargs["top_p"], 0.9)
            self.assertEqual(kwargs["max_tokens"], expected_budgets[call_idx])
            self.assertEqual(kwargs["response_format"], expected_schemas[call_idx])

        # Verify index conversion: answer == options[correctAnswerIndex]
        self.assertEqual(res["questions"][0]["answer"], tech_b1[0]["options"][tech_b1[0]["correctAnswerIndex"]])

        # Invalid correctAnswerIndex on one item preserves the other 9 valid items and regenerates ONLY 1 slot
        bad_tech_b2 = [dict(q) for q in tech_b2]
        bad_tech_b2[1] = {
            "question": bad_tech_b2[1]["question"],
            "options": ["Choice 1", "Choice 2", "Choice 3", "Choice 4"],
            "correctAnswerIndex": 4,
            "category": "Technical",
        }
        replacement_q = {
            "question": "Replacement Tech Question",
            "options": ["Opt1", "Opt2", "Opt3", "Opt4"],
            "correctAnswerIndex": 2,
            "category": "Technical",
        }
        with patch.object(
            svc,
            "ask_gemini",
            side_effect=[
                json.dumps(tech_b1),
                json.dumps(bad_tech_b2),
                json.dumps(replacement_q),
                json.dumps(apt_b3),
                json.dumps(comm_b4),
            ],
        ) as mocked_rep:
            rep_res = svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="Python")
            )

        self.assertEqual(mocked_rep.call_count, 5)
        self.assertTrue(rep_res["success"])
        self.assertEqual(len(rep_res["questions"]), 10)
        rep_items = [q for q in rep_res["questions"] if q["question"] == "Replacement Tech Question"]
        self.assertEqual(len(rep_items), 1)
        self.assertEqual(rep_items[0]["answer"], "Opt3")
        _, rep_kwargs = mocked_rep.call_args_list[2]
        self.assertEqual(rep_kwargs["response_format"], self.val.ASSESSMENT_SINGLE_SCHEMA)
        self.assertEqual(rep_kwargs["max_tokens"], 350)

    def test_course_generate_and_topic_content_validation_and_settings(self):
        svc = self.mods["course_service"]
        bad_course = _valid_course()[:1]  # only 1 module instead of 3
        good_course = _valid_course()

        with patch.object(
            svc,
            "ask_gemini",
            side_effect=[json.dumps(bad_course), json.dumps(good_course)],
        ) as mocked_ask:
            res = svc.generate_course(SimpleNamespace(user_email="u@example.com", role="Backend Developer"))

        self.assertEqual(mocked_ask.call_count, 2)
        self.assertTrue(res["success"])
        self.assertEqual(len(res["modules"]), 3)
        _, kwargs = mocked_ask.call_args_list[0]
        self.assertEqual(kwargs["response_format"], self.val.COURSE_GENERATE_SCHEMA)
        self.assertEqual(kwargs["num_ctx"], 8192)
        self.assertEqual(kwargs["max_tokens"], 4500)

        bad_topic = _valid_indexed_topic_content()
        bad_topic["quiz"][0]["correctAnswerIndex"] = 4  # out of range
        replacement_quiz = {
            "question": "Which JWT segment stores claims?",
            "options": ["Header", "Payload", "Signature", "Salt"],
            "correctAnswerIndex": 1,
        }

        with patch.object(
            svc,
            "ask_gemini",
            side_effect=[json.dumps(bad_topic), json.dumps(replacement_quiz)],
        ) as mocked_topic_ask:
            t_res = svc.generate_topic_content(SimpleNamespace(topic="JWT Authentication"))

        self.assertEqual(mocked_topic_ask.call_count, 2)
        self.assertTrue(t_res["success"])
        self.assertEqual(t_res["data"]["quiz"][0]["correctAnswer"], "Payload")
        self.assertNotIn("correctAnswerIndex", t_res["data"]["quiz"][0])
        _, t_kwargs = mocked_topic_ask.call_args_list[0]
        self.assertEqual(t_kwargs["response_format"], self.val.TOPIC_CONTENT_SCHEMA)
        self.assertEqual(t_kwargs["num_ctx"], 4096)
        self.assertEqual(t_kwargs["max_tokens"], 1200)
        _, rep_kwargs = mocked_topic_ask.call_args_list[1]
        self.assertEqual(rep_kwargs["response_format"], self.val.TOPIC_QUIZ_ITEM_SCHEMA)

    def test_topic_content_index_conversion_invalid_indices_and_partial_quiz_recovery(self):
        # 1. Index conversion & rejection of invalid indices / duplicate options
        raw_quiz = {
            "question": "What does JWT signature verify?",
            "options": ["Encryption", "Integrity and authenticity", "Compression", "Routing"],
            "correctAnswerIndex": 1,
        }
        conv, err = self.val.validate_and_convert_topic_quiz_item(raw_quiz)
        self.assertIsNone(err)
        self.assertEqual(conv["correctAnswer"], "Integrity and authenticity")
        self.assertNotIn("correctAnswerIndex", conv)

        for bad_idx in (-1, 4, True, False, None, "1", 1.5):
            c_item, c_err = self.val.validate_and_convert_topic_quiz_item(dict(raw_quiz, correctAnswerIndex=bad_idx))
            self.assertIsNone(c_item)
            self.assertIsNotNone(c_err)

        for bad_opts in (
            ["Encryption", "encryption ", "Compression", "Routing"],
            ["Option A", "Option B", "Option C", "Option D"],
            ["...", "Integrity", "Compression", "Routing"],
        ):
            c_item, c_err = self.val.validate_and_convert_topic_quiz_item(dict(raw_quiz, options=bad_opts))
            self.assertIsNone(c_item)
            self.assertIsNotNone(c_err)

        # 2. Partial quiz recovery: preserves valid item 1 + content/notes/examples, replaces only invalid item 2
        svc = self.mods["course_service"]
        mixed_topic = _valid_indexed_topic_content()
        mixed_topic["quiz"].append(
            {
                "question": "Why verify JWT exp claim?",
                "options": ["Expiry", "expiry ", "Size", "Speed"],  # duplicate option
                "correctAnswerIndex": 0,
            }
        )
        replacement_q2 = {
            "question": "Why check the JWT exp claim?",
            "options": ["Compress JSON", "Reject expired tokens", "Skip TLS", "Hash passwords"],
            "correctAnswerIndex": 1,
        }
        with patch.object(
            svc,
            "ask_gemini",
            side_effect=[json.dumps(mixed_topic), json.dumps(replacement_q2)],
        ) as mocked_ask:
            res = svc.generate_topic_content(SimpleNamespace(topic="JWT Authentication"))

        self.assertTrue(res["success"])
        self.assertEqual(mocked_ask.call_count, 2)
        self.assertEqual(len(res["data"]["quiz"]), 2)
        self.assertEqual(res["data"]["quiz"][0]["correctAnswer"], "Payload")
        self.assertEqual(res["data"]["quiz"][1]["correctAnswer"], "Reject expired tokens")
        for q in res["data"]["quiz"]:
            self.assertNotIn("correctAnswerIndex", q)

        # 3. Fails safely if quiz item replacement also fails (never defaults to index 0)
        always_bad = dict(mixed_topic)
        always_bad["quiz"] = [dict(raw_quiz, correctAnswerIndex=9)]
        with patch.object(
            svc,
            "ask_gemini",
            side_effect=[json.dumps(always_bad), json.dumps(raw_quiz | {"correctAnswerIndex": 9}), json.dumps(raw_quiz | {"correctAnswerIndex": 9})],
        ):
            fail_res = svc.generate_topic_content(SimpleNamespace(topic="JWT Authentication"))
        self.assertFalse(fail_res["success"])

    def test_topic_weak_areas_and_interview_question_retries(self):
        ta_svc = self.mods["topic_assessment_service"]
        too_many = json.dumps({"weak_areas": [f"Area {i}" for i in range(1, 9)]})
        valid_json = json.dumps({"weak_areas": ["Area 1", "Area 2", "Area 3"]})
        with patch.object(
            ta_svc,
            "ask_gemini",
            side_effect=[too_many, valid_json],
        ) as mocked_ta:
            ta_res = ta_svc.submit_topic_assessment(
                SimpleNamespace(user_email="u@example.com", topic="Indexes", score=4)
            )
        self.assertEqual(mocked_ta.call_count, 2)
        self.assertTrue(ta_res["success"])
        self.assertEqual(ta_res["weak_areas"], ["Area 1", "Area 2", "Area 3"])
        _, ta_kwargs = mocked_ta.call_args_list[0]
        self.assertEqual(ta_kwargs["response_format"], self.val.TOPIC_WEAK_AREAS_SCHEMA)
        self.assertEqual(ta_kwargs["timeout"], 180.0)

        interview_svc = self.mods["interview_service"]
        with patch.object(
            interview_svc,
            "ask_gemini",
            side_effect=[
                json.dumps({"question": "What is REST?"}),
                json.dumps({"question": "How do you paginate large SQL tables efficiently?"}),
            ],
        ) as mocked_next:
            q = interview_svc.generate_question("Backend Developer", "Intermediate", ["What is REST?"])
        self.assertEqual(mocked_next.call_count, 2)
        self.assertEqual(q, "How do you paginate large SQL tables efficiently?")

    def test_task_specific_timeout_forwarding_ignores_smaller_global_env(self):
        ollama_svc = self.mods["ollama_service"]
        interview_svc = self.mods["interview_service"]
        assess_svc = self.mods["assessment_generation_service"]
        course_svc = self.mods["course_service"]
        ta_svc = self.mods["topic_assessment_service"]

        seen_timeouts: list[float] = []

        def fake_urlopen_for(reply_payload):
            def _opener(req, timeout=0):
                seen_timeouts.append(timeout)
                return _FakeHTTPResponse(json.dumps({"message": {"content": reply_payload}}))
            return _opener

        with patch.dict(os.environ, {"OLLAMA_TIMEOUT_SECONDS": "120"}, clear=False):
            self.db["career_details"].insert_one({"user_email": "t@example.com", "job_role": "Backend Developer"})
            self.db["assessments"].insert_one({"user_email": "t@example.com", "level": "Intermediate"})

            with patch(
                "urllib.request.urlopen",
                side_effect=fake_urlopen_for(json.dumps({"question": "What is HTTP?"})),
            ):
                interview_svc.start_interview(SimpleNamespace(user_email="t@example.com"))
            with patch(
                "urllib.request.urlopen",
                side_effect=fake_urlopen_for(json.dumps({"question": "What is TCP?"})),
            ):
                interview_svc.generate_question("Backend Developer", "Intermediate", ["What is HTTP?"])
            doc = self.db["interviews"].docs[-1]
            doc["total_questions"] = 1
            doc["started_at"] = datetime.utcnow() - timedelta(seconds=10)
            with patch("urllib.request.urlopen", side_effect=fake_urlopen_for(json.dumps(_valid_eval(8)))):
                interview_svc.submit_answer(SimpleNamespace(interview_id=doc["_id"], answer="Stateless protocol."))
            tech_b1, tech_b2, apt_b3, comm_b4 = _valid_adaptive_indexed_batches()
            assess_responses = [json.dumps(tech_b1), json.dumps(tech_b2), json.dumps(apt_b3), json.dumps(comm_b4)]
            assess_idx = {"i": 0}

            def assess_opener(req, timeout=0):
                seen_timeouts.append(timeout)
                payload = assess_responses[assess_idx["i"]]
                assess_idx["i"] += 1
                return _FakeHTTPResponse(json.dumps({"message": {"content": payload}}))

            with patch("urllib.request.urlopen", side_effect=assess_opener):
                assess_svc.generate_assessment_questions_with_ai(
                    SimpleNamespace(role="Backend Developer", description="Python")
                )
            with patch("urllib.request.urlopen", side_effect=fake_urlopen_for(json.dumps(_valid_indexed_topic_content()))):
                course_svc.generate_topic_content(SimpleNamespace(topic="JWT"))
            with patch(
                "urllib.request.urlopen",
                side_effect=fake_urlopen_for(json.dumps({"weak_areas": ["Indexes", "Joins"]})),
            ):
                ta_svc.submit_topic_assessment(SimpleNamespace(user_email="t@example.com", topic="SQL", score=4))
            with patch("urllib.request.urlopen", side_effect=fake_urlopen_for(json.dumps(_valid_course()))):
                course_svc.generate_course(SimpleNamespace(user_email="t@example.com", role="Backend Developer"))

        self.assertEqual(seen_timeouts, [120.0, 120.0, 180.0, 180.0, 180.0, 180.0, 180.0, 240.0, 180.0, 900.0])

        with patch.dict(os.environ, {"OLLAMA_TIMEOUT_COURSE_GENERATE": "1050"}, clear=False):
            self.assertEqual(ollama_svc.get_task_timeout("course_generate"), 1050.0)

    def test_weak_areas_validator_rejects_invalid_counts_duplicates_and_bullets(self):
        self.assertIsNone(self.val.validate_topic_weak_areas({"weak_areas": ["SQL Joins"]}))
        for bad_payload in (
            {"weak_areas": []},
            {"weak_areas": [f"Area {i}" for i in range(1, 7)]},
            {"weak_areas": [f"Area {i}" for i in range(1, 9)]},
            {"weak_areas": ["SQL Joins", "sql joins"]},
            {"weak_areas": ["1. SQL Joins"]},
            {"weak_areas": ["- SQL Joins"]},
            {"weak_areas": ["Line 1\nLine 2"]},
            {"weak_areas": ["   "]},
        ):
            self.assertIsNotNone(self.val.validate_topic_weak_areas(bad_payload))

        ta_svc = self.mods["topic_assessment_service"]
        bad_eight = json.dumps({"weak_areas": [f"Weak {i}" for i in range(1, 9)]})
        with patch.object(ta_svc, "ask_gemini", side_effect=[bad_eight, bad_eight]):
            res = ta_svc.submit_topic_assessment(
                SimpleNamespace(user_email="u2@example.com", topic="SQL Joins", score=3)
            )
        self.assertFalse(res["success"])
        self.assertIsNone(self.db["topic_assessments"].find_one({"user_email": "u2@example.com"}))

    def test_course_timeout_falls_back_to_modules_and_rejects_incomplete_course(self):
        course_svc = self.mods["course_service"]
        valid_modules = _valid_course()

        with patch.object(
            course_svc,
            "ask_gemini",
            side_effect=[
                "AI Error: Ollama request timed out after 900s",
                json.dumps(valid_modules[0]),
                json.dumps(valid_modules[1]),
                json.dumps(valid_modules[2]),
            ],
        ) as mocked_ask:
            res = course_svc.generate_course(
                SimpleNamespace(user_email="course_ok@example.com", role="Backend Developer")
            )

        self.assertTrue(res["success"])
        self.assertEqual(len(res["modules"]), 3)
        self.assertEqual(mocked_ask.call_count, 4)
        saved = self.db["courses"].find_one({"user_email": "course_ok@example.com"})
        self.assertIsNotNone(saved)
        self.assertEqual(len(saved["modules"]), 3)

        # Incomplete course (fallback module also invalid) must NOT save anything to MongoDB
        incomplete_mod = dict(valid_modules[1])
        incomplete_mod["topics"] = valid_modules[1]["topics"][:2]
        with patch.object(
            course_svc,
            "ask_gemini",
            side_effect=[
                "AI Error: Ollama request timed out after 900s",
                json.dumps(valid_modules[0]),
                json.dumps(incomplete_mod),
                json.dumps(incomplete_mod),
            ],
        ):
            bad_res = course_svc.generate_course(
                SimpleNamespace(user_email="course_bad@example.com", role="Backend Developer")
            )

        self.assertFalse(bad_res["success"])
        self.assertIsNone(self.db["courses"].find_one({"user_email": "course_bad@example.com"}))

    def test_assessment_truncated_three_question_batch_splits_2_plus_1_and_preserves_completed(self):
        assess_svc = self.mods["assessment_generation_service"]
        tech_b1, tech_b2, apt_b3, comm_b4 = _valid_adaptive_indexed_batches()

        # Batch 1 & Batch 2 succeed; Batch 3 (3 Aptitude) hits done_reason="length" (even with valid JSON!)
        # Must reject truncated batch, split into 2 Aptitude + 1 Aptitude, and preserve Tech batches!
        call_plan = [
            (json.dumps(tech_b1), "stop", 210, 420),
            (json.dumps(tech_b2), "stop", 230, 430),
            (json.dumps(apt_b3), "length", 240, 900),  # valid JSON but done_reason=length!
            (json.dumps(apt_b3[:2]), "stop", 220, 410),
            (json.dumps(apt_b3[2]), "stop", 180, 190),
            (json.dumps(comm_b4), "stop", 240, 620),
        ]
        call_idx = {"i": 0}
        requested_sizes: list[int] = []

        def fake_ask(_prompt, **kwargs):
            requested_sizes.append(
                1 if kwargs["response_format"] == self.val.ASSESSMENT_SINGLE_SCHEMA else kwargs["response_format"]["minItems"]
            )
            body, reason, p_tok, e_tok = call_plan[call_idx["i"]]
            call_idx["i"] += 1
            if kwargs.get("metadata_out") is not None:
                kwargs["metadata_out"].update(
                    {"done_reason": reason, "prompt_eval_count": p_tok, "eval_count": e_tok}
                )
            return body

        diagnostics: list[dict] = []
        with patch.object(assess_svc, "ask_gemini", side_effect=fake_ask):
            res = assess_svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="Python"),
                diagnostics_out=diagnostics,
            )

        self.assertTrue(res["success"])
        self.assertEqual(len(res["questions"]), 10)
        self.assertEqual(requested_sizes, [2, 2, 3, 2, 1, 3])
        # Preserved completed batches untouched
        returned_qs = [q["question"] for q in res["questions"]]
        for q in tech_b1 + tech_b2:
            self.assertIn(q["question"], returned_qs)
        self.assertEqual(diagnostics[2]["done_reason"], "length")
        self.assertEqual(diagnostics[2]["retry_reason"], "truncated_length")

    def test_assessment_truncated_two_question_batch_splits_to_single_questions_with_retry(self):
        assess_svc = self.mods["assessment_generation_service"]
        tech_b1, tech_b2, apt_b3, comm_b4 = _valid_adaptive_indexed_batches()

        # Batch 1 (2 Tech) truncates -> splits to 1 + 1.
        # First single-question call ALSO truncates -> bounded single retry with num_predict=450 succeeds!
        call_plan = [
            ('[{"question":"partial', "length", 200, 650),
            ('{"question":"partial', "length", 180, 350),
            (json.dumps(tech_b1[0]), "stop", 190, 210),
            (json.dumps(tech_b1[1]), "stop", 185, 205),
            (json.dumps(tech_b2), "stop", 220, 400),
            (json.dumps(apt_b3), "stop", 230, 610),
            (json.dumps(comm_b4), "stop", 240, 620),
        ]
        call_idx = {"i": 0}
        seen_predicts: list[int] = []

        def fake_ask(_prompt, **kwargs):
            seen_predicts.append(kwargs["max_tokens"])
            body, reason, p_tok, e_tok = call_plan[call_idx["i"]]
            call_idx["i"] += 1
            if kwargs.get("metadata_out") is not None:
                kwargs["metadata_out"].update(
                    {"done_reason": reason, "prompt_eval_count": p_tok, "eval_count": e_tok}
                )
            return body

        with patch.object(assess_svc, "ask_gemini", side_effect=fake_ask):
            res = assess_svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="Python")
            )

        self.assertTrue(res["success"])
        self.assertEqual(len(res["questions"]), 10)
        self.assertEqual(seen_predicts, [650, 350, 450, 350, 650, 900, 900])

    def test_assessment_duplicate_across_batches_replaces_only_duplicate_and_preserves_valid(self):
        assess_svc = self.mods["assessment_generation_service"]
        tech_b1, tech_b2, apt_b3, comm_b4 = _valid_adaptive_indexed_batches()

        # Tech Batch 2 item 1 duplicates Tech Batch 1 item 0 with punctuation/case diff
        dup_tech_b2 = [dict(q) for q in tech_b2]
        dup_tech_b2[1] = {
            "question": f"  {tech_b1[0]['question'].lower()} ? ",
            "options": ["Alpha", "Beta", "Gamma", "Delta"],
            "correctAnswerIndex": 1,
            "category": "Technical",
        }
        replacement_tech = {
            "question": "Unique Technical Replacement",
            "options": ["10", "20", "30", "40"],
            "correctAnswerIndex": 2,
            "category": "Technical",
        }

        with patch.object(
            assess_svc,
            "ask_gemini",
            side_effect=[
                json.dumps(tech_b1),
                json.dumps(dup_tech_b2),
                json.dumps(replacement_tech),
                json.dumps(apt_b3),
                json.dumps(comm_b4),
            ],
        ) as mocked_ask:
            res = assess_svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="Python")
            )

        self.assertTrue(res["success"])
        self.assertEqual(len(res["questions"]), 10)
        self.assertEqual(mocked_ask.call_count, 5)

        returned_questions = [q["question"] for q in res["questions"]]
        for q in tech_b1 + [dup_tech_b2[0]] + apt_b3 + comm_b4:
            self.assertIn(q["question"], returned_questions)
        self.assertIn("Unique Technical Replacement", returned_questions)

        counts = {}
        for q in res["questions"]:
            counts[q["category"]] = counts.get(q["category"], 0) + 1
        self.assertEqual(counts, {"Technical": 4, "Aptitude": 3, "Communication": 3})

    def test_assessment_duplicate_within_batch_replaces_only_invalid_slot(self):
        assess_svc = self.mods["assessment_generation_service"]
        tech_b1, tech_b2, apt_b3, comm_b4 = _valid_adaptive_indexed_batches()

        dup_tech_b1 = [dict(q) for q in tech_b1]
        dup_tech_b1[1] = {
            "question": f"{tech_b1[0]['question']}!",
            "options": ["One", "Two", "Three", "Four"],
            "correctAnswerIndex": 1,
            "category": "Technical",
        }
        replacement_tech = {
            "question": "Unique Technical Replacement",
            "options": ["X1", "X2", "X3", "X4"],
            "correctAnswerIndex": 0,
            "category": "Technical",
        }

        with patch.object(
            assess_svc,
            "ask_gemini",
            side_effect=[
                json.dumps(dup_tech_b1),
                json.dumps(replacement_tech),
                json.dumps(tech_b2),
                json.dumps(apt_b3),
                json.dumps(comm_b4),
            ],
        ) as mocked_ask:
            res = assess_svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="Python")
            )

        self.assertTrue(res["success"])
        self.assertEqual(len(res["questions"]), 10)
        self.assertEqual(mocked_ask.call_count, 5)
        self.assertIn("Unique Technical Replacement", [q["question"] for q in res["questions"]])

    def test_assessment_exhausted_retry_budget_fails_cleanly_without_partial_results(self):
        assess_svc = self.mods["assessment_generation_service"]
        tech_b1, tech_b2, apt_b3, comm_b4 = _valid_adaptive_indexed_batches()

        dup_tech_b2 = [dict(q) for q in tech_b2]
        dup_tech_b2[1] = dict(tech_b1[0])  # duplicate Technical item

        always_dup = json.dumps(tech_b1[0])
        with patch.object(
            assess_svc,
            "ask_gemini",
            side_effect=[
                json.dumps(tech_b1),
                json.dumps(dup_tech_b2),
                always_dup,
                always_dup,
                always_dup,
            ],
        ) as mocked_ask:
            res = assess_svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="Python")
            )

        self.assertFalse(res["success"])
        self.assertNotIn("questions", res)
        self.assertEqual(mocked_ask.call_count, 5)

    def test_ollama_per_request_metadata_isolated_across_concurrent_calls(self):
        import concurrent.futures

        ollama_svc = self.mods["ollama_service"]

        def fake_urlopen(req, timeout=0):
            payload = json.loads(req.data.decode("utf-8"))
            prompt_text = payload["messages"][0]["content"]
            if "SLOW_TRUNCATED" in prompt_text:
                import time as _time
                _time.sleep(0.05)
                return _FakeHTTPResponse(
                    json.dumps({"message": {"content": "{}"}, "done_reason": "length", "eval_count": 350})
                )
            return _FakeHTTPResponse(
                json.dumps({"message": {"content": "{}"}, "done_reason": "stop", "eval_count": 42})
            )

        meta_a: dict = {}
        meta_b: dict = {}
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                fut_a = pool.submit(ollama_svc.generate_chat_response, "SLOW_TRUNCATED", metadata_out=meta_a)
                fut_b = pool.submit(ollama_svc.generate_chat_response, "FAST_STOP", metadata_out=meta_b)
                fut_a.result()
                fut_b.result()

        self.assertEqual(meta_a["done_reason"], "length")
        self.assertEqual(meta_a["eval_count"], 350)
        self.assertEqual(meta_b["done_reason"], "stop")
        self.assertEqual(meta_b["eval_count"], 42)

    def test_assessment_index_conversion_invalid_indices_and_duplicate_options(self):
        valid_raw = {
            "question": "What does HTTP 201 indicate?",
            "options": ["OK", "Created", "No Content", "Bad Request"],
            "correctAnswerIndex": 1,
            "category": "Technical",
        }
        converted, err = self.val.validate_and_convert_indexed_assessment_item(valid_raw)
        self.assertIsNone(err)
        self.assertEqual(
            converted,
            {
                "question": "What does HTTP 201 indicate?",
                "options": ["OK", "Created", "No Content", "Bad Request"],
                "answer": "Created",
                "category": "Technical",
            },
        )
        self.assertNotIn("correctAnswerIndex", converted)

        # Invalid indices must be rejected (never default to 0)
        for bad_idx in (-1, 4, True, False, None, "1", 1.5):
            bad_item = dict(valid_raw, correctAnswerIndex=bad_idx)
            c_item, c_err = self.val.validate_and_convert_indexed_assessment_item(bad_item)
            self.assertIsNone(c_item)
            self.assertIsNotNone(c_err)

        # Duplicate / placeholder / punctuation-only options must be rejected
        for bad_opts in (
            ["Created", "created ", "No Content", "Bad Request"],
            ["Option A", "Option B", "Option C", "Option D"],
            ["...", "Created", "No Content", "Bad Request"],
            ["OK", "Created", "No Content"],
        ):
            bad_item = dict(valid_raw, options=bad_opts)
            c_item, c_err = self.val.validate_and_convert_indexed_assessment_item(bad_item)
            self.assertIsNone(c_item)
            self.assertIsNotNone(c_err)

    def test_assessment_validator_rejects_duplicates_leaked_index_and_wrong_distribution(self):
        valid_10 = _valid_assessment()
        self.assertIsNone(self.val.validate_assessment_questions(valid_10))

        leaked_10 = [dict(q) for q in valid_10]
        leaked_10[0] = dict(leaked_10[0], correctAnswerIndex=1)
        self.assertIsNotNone(self.val.validate_assessment_questions(leaked_10))

        dup_10 = [dict(q) for q in valid_10]
        dup_10[9] = {
            "question": f"  {valid_10[0]['question'].lower()}? ",
            "options": ["A", "B", "C", "D"],
            "answer": "B",
            "category": "Communication",
        }
        self.assertIsNotNone(self.val.validate_assessment_questions(dup_10))

        skewed_10 = [dict(q) for q in valid_10]
        skewed_10[9]["category"] = "Technical"  # 5 Technical, 3 Aptitude, 2 Communication
        self.assertIsNotNone(self.val.validate_assessment_questions(skewed_10))

    def test_database_startup_does_not_log_mongo_credentials(self):
        import io
        from contextlib import redirect_stdout

        class _FakeMongoClient:
            def __init__(self):
                self.admin = types.SimpleNamespace(command=lambda *_args, **_kwargs: {"ok": 1})

            def __getitem__(self, name):
                return {"name": name}

        fake_pymongo = types.ModuleType("pymongo")
        fake_pymongo.MongoClient = lambda *_args, **_kwargs: _FakeMongoClient()

        stdout_buf = io.StringIO()
        with patch.dict(
            os.environ,
            {
                "MONGO_URL": "mongodb+srv://dbuser:supersecretpass@cluster.example.net/app",
                "DATABASE_NAME": "ai_interview_assistant",
            },
            clear=False,
        ), _patch_sys_modules_keys({"pymongo": fake_pymongo}):
            sys.modules.pop("database", None)
            sys.modules.pop("database.db", None)
            with redirect_stdout(stdout_buf):
                import database.db as db_mod
            self.assertEqual(db_mod.db, {"name": "ai_interview_assistant"})
            sys.modules.pop("database", None)
            sys.modules.pop("database.db", None)

        printed = stdout_buf.getvalue()
        self.assertIn("Database: ai_interview_assistant", printed)
        self.assertNotIn("supersecretpass", printed)
        self.assertNotIn("dbuser", printed)
        self.assertNotIn("mongodb+srv://", printed)

    def test_interview_question_validator_rejects_contamination_duplicates_and_incomplete(self):
        # Clean question passes
        clean, err = self.val.validate_interview_question_payload(
            {"question": "How do database indexes speed up SELECT queries?"}
        )
        self.assertIsNone(err)
        self.assertEqual(clean, "How do database indexes speed up SELECT queries?")

        # Questions followed by evaluation JSON
        for bad_q in (
            'What is REST?\n{"overall": 8, "technical": 80}',
            'What is REST? "feedback": "Good answer."',
            "What is REST? {overall: 9}",
        ):
            _, q_err = self.val.validate_interview_question_payload({"question": bad_q})
            self.assertIsNotNone(q_err, bad_q)

        # Questions containing weak-area lists
        for bad_q in (
            "What is REST?\nWeak areas:\n- Status codes\n- Caching",
            "What is REST?\n- Weak area 1\n- Weak area 2",
            "Weak areas: SQL Joins, Indexes?",
        ):
            _, q_err = self.val.validate_interview_question_payload({"question": bad_q})
            self.assertIsNotNone(q_err, bad_q)

        # Questions containing prompt instructions
        for bad_q in (
            "What is REST?\nRules:\n- No numbering\n- Maximum two lines",
            "Rules: Generate one interview question about REST?",
            "What is REST? Return ONLY valid JSON.",
        ):
            _, q_err = self.val.validate_interview_question_payload({"question": bad_q})
            self.assertIsNotNone(q_err, bad_q)

        # Empty or incomplete questions
        for bad_q in ("", "   ", "What is", "Explain TCP without question mark", "What? Why?"):
            _, q_err = self.val.validate_interview_question_payload({"question": bad_q})
            self.assertIsNotNone(q_err, bad_q)

        # Duplicate consecutive question (normalized)
        asked = {self.val.normalize_question_text("What is a REST API?")}
        _, dup_err = self.val.validate_interview_question_payload(
            {"question": "  what is a rest api  ? "},
            existing_questions=asked,
        )
        self.assertIsNotNone(dup_err)

    def test_interview_start_and_next_reject_truncated_and_contaminated_without_persisting(self):
        interview_svc = self.mods["interview_service"]
        self.db["career_details"].insert_one({"user_email": "clean@example.com", "job_role": "Backend Developer"})
        self.db["assessments"].insert_one({"user_email": "clean@example.com", "level": "Intermediate"})

        # start_interview rejects truncated (done_reason=length) even if JSON parses, and retries concisely
        def start_side_effect(_prompt, **kwargs):
            if start_side_effect.calls == 0:
                start_side_effect.calls += 1
                if kwargs.get("metadata_out") is not None:
                    kwargs["metadata_out"].update({"done_reason": "length", "eval_count": 160})
                return json.dumps({"question": "What is a Python decorator?"})
            start_side_effect.calls += 1
            if kwargs.get("metadata_out") is not None:
                kwargs["metadata_out"].update({"done_reason": "stop", "eval_count": 20})
            return json.dumps({"question": "How do you prevent SQL injection in Python APIs?"})

        start_side_effect.calls = 0
        with patch.object(interview_svc, "ask_gemini", side_effect=start_side_effect):
            start_res = interview_svc.start_interview(SimpleNamespace(user_email="clean@example.com"))

        self.assertTrue(start_res["success"])
        self.assertEqual(start_res["question"], "How do you prevent SQL injection in Python APIs?")
        self.assertEqual(start_side_effect.calls, 2)

        # If all start attempts are contaminated or truncated, nothing is persisted in MongoDB
        before_count = len(self.db["interviews"].docs)
        with patch.object(
            interview_svc,
            "ask_gemini",
            return_value=json.dumps({"question": "What is SQL?\nRules:\n- No numbering"}),
        ):
            fail_start = interview_svc.start_interview(SimpleNamespace(user_email="clean@example.com"))
        self.assertFalse(fail_start["success"])
        self.assertEqual(len(self.db["interviews"].docs), before_count)

        # generate_question rejects contaminated + duplicate attempts and succeeds on bounded retry
        with patch.object(
            interview_svc,
            "ask_gemini",
            side_effect=[
                json.dumps({"question": "How do you prevent SQL injection in Python APIs?"}),
                json.dumps({"question": 'What is caching?\n{"overall": 7}'}),
                json.dumps({"question": "When would you choose Redis caching over database indexing?"}),
            ],
        ) as mocked_next:
            next_q = interview_svc.generate_question(
                "Backend Developer",
                "Intermediate",
                ["How do you prevent SQL injection in Python APIs?"],
                last_answer="Parameterized queries bind user input separately from SQL commands.",
            )
        self.assertEqual(mocked_next.call_count, 3)
        self.assertEqual(next_q, "When would you choose Redis caching over database indexing?")
        # Verify follow-up prompt passed candidate's previous answer
        self.assertIn("Parameterized queries", mocked_next.call_args_list[0][0][0])

    def test_interview_eval_sanitizes_history_and_forbids_rewarding_unmentioned_concepts(self):
        interview_svc = self.mods["interview_service"]
        self.db["career_details"].insert_one({"user_email": "eval@example.com", "job_role": "Backend Developer"})
        self.db["assessments"].insert_one({"user_email": "eval@example.com", "level": "Intermediate"})

        # Seed legacy-style contaminated question in DB to verify defense-in-depth sanitization
        inserted = self.db["interviews"].insert_one(
            {
                "user_email": "eval@example.com",
                "role": "Backend Developer",
                "level": "Intermediate",
                "status": "started",
                "started_at": datetime.utcnow() - timedelta(seconds=10),
                "current_question": 0,
                "total_questions": 1,
                "questions": [
                    {
                        "id": 1,
                        "question": "What is a REST API?\nRules:\n- No numbering\nWeak areas:\n- HTTP",
                        "answer": "",
                        "score": 0,
                        "feedback": "",
                    }
                ],
            }
        )

        captured_prompts: list[str] = []

        def fake_eval(prompt, **_kwargs):
            captured_prompts.append(prompt)
            return json.dumps(_valid_eval(5))

        with patch.object(interview_svc, "ask_gemini", side_effect=fake_eval):
            res = interview_svc.submit_answer(
                SimpleNamespace(interview_id=inserted.inserted_id, answer="It uses HTTP endpoints.")
            )

        self.assertTrue(res["success"])
        self.assertEqual(len(captured_prompts), 1)
        eval_prompt = captured_prompts[0]
        self.assertIn("What is a REST API?", eval_prompt)
        self.assertNotIn("Weak areas:", eval_prompt)
        self.assertNotIn("- No numbering", eval_prompt)
        self.assertIn("Do NOT reward or assume concepts the candidate never mentioned", eval_prompt)


@unittest.skipUnless(
    os.getenv("RUN_LIVE_OLLAMA_TESTS") == "1",
    "Set RUN_LIVE_OLLAMA_TESTS=1 to test all 7 AI tasks against live Ollama.",
)
class TestLiveOllamaAllSevenTasks(unittest.TestCase):
    def setUp(self):
        self.mods = _import_services()
        self.db = self.mods["db"]
        health = self.mods["ollama_service"].check_ollama_health()
        self.assertTrue(health["ok"], f"Ollama unreachable: {health}")
        self.assertTrue(health["model_available"], f"Configured model missing: {health}")

    def test_all_seven_tasks_live(self):
        interview_svc = self.mods["interview_service"]
        assess_svc = self.mods["assessment_generation_service"]
        course_svc = self.mods["course_service"]
        ta_svc = self.mods["topic_assessment_service"]

        self.db["career_details"].insert_one({"user_email": "live@example.com", "job_role": "Backend Developer"})
        self.db["assessments"].insert_one({"user_email": "live@example.com", "level": "Intermediate"})

        # 1. interview_start
        start_res = interview_svc.start_interview(SimpleNamespace(user_email="live@example.com"))
        self.assertTrue(start_res["success"], start_res)
        self.assertIsNone(
            self.mods["ai_validation"].validate_interview_question_text(start_res["question"]),
            start_res["question"],
        )

        # 2. interview_next
        next_q = interview_svc.generate_question(
            "Backend Developer",
            "Intermediate",
            [start_res["question"]],
            last_answer="Connection pooling reuses open DB connections to reduce handshake overhead.",
        )
        self.assertIsNotNone(next_q)
        asked_norm = {self.mods["ai_validation"].normalize_question_text(start_res["question"])}
        self.assertIsNone(
            self.mods["ai_validation"].validate_interview_question_text(
                next_q,
                existing_questions=asked_norm,
            ),
            next_q,
        )

        # 3. interview_eval
        doc = self.db["interviews"].docs[0]
        doc["total_questions"] = 1
        doc["started_at"] = datetime.utcnow() - timedelta(seconds=15)
        eval_res = interview_svc.submit_answer(
            SimpleNamespace(
                interview_id=start_res["interview_id"],
                answer="Use connection pooling, parameterized queries, and proper indexing to avoid N+1 and full-table scans.",
            )
        )
        self.assertTrue(eval_res["success"], eval_res)
        self.assertGreaterEqual(eval_res["overall_score"], 0)
        self.assertLessEqual(eval_res["overall_score"], 10)
        for key in ("technical_score", "communication_score", "confidence_score", "problem_solving_score"):
            self.assertGreaterEqual(eval_res[key], 0)
            self.assertLessEqual(eval_res[key], 100)
        self.assertEqual(len(eval_res["strengths"]), 3)
        self.assertEqual(len(eval_res["weaknesses"]), 3)
        self.assertEqual(len(eval_res["next_steps"]), 3)

        # 4. assessment_generate (fast hybrid bank) + live AI batch check
        assess_res = assess_svc.generate_assessment_questions(
            SimpleNamespace(role="Backend Developer", description="Python, FastAPI, MongoDB, REST APIs")
        )
        self.assertTrue(assess_res["success"], assess_res)
        self.assertEqual(len(assess_res["questions"]), 10)

        # 5. topic_content
        topic_res = course_svc.generate_topic_content(SimpleNamespace(topic="JWT Authentication"))
        self.assertTrue(topic_res["success"], topic_res)

        # 6. topic_weak_areas
        ta_res = ta_svc.submit_topic_assessment(
            SimpleNamespace(user_email="live@example.com", topic="SQL Joins", score=4)
        )
        self.assertTrue(ta_res["success"], ta_res)
        self.assertTrue(1 <= len(ta_res["weak_areas"]) <= 5)

        # 7. course_generate
        course_res = course_svc.generate_course(
            SimpleNamespace(user_email="live@example.com", role="Backend Developer")
        )
        self.assertTrue(course_res["success"], course_res)
        self.assertEqual(len(course_res["modules"]), 3)


if __name__ == "__main__":
    unittest.main()
