"""Offline regression & latency tests for hybrid MongoDB + curated assessment question bank."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import statistics
import sys
import time
from types import SimpleNamespace
import types
import unittest
import urllib.error
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = BACKEND_DIR.parent / "Frontend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import HTTPException as _PreloadedFastAPIHTTPException  # noqa: F401
from tests.test_ai_validation_and_tasks import _FakeDatabase, _FakeHTTPResponse  # noqa: E402

_STACK_MODULES = (
    "services.ollama_service",
    "services.ai_validation",
    "services.ai_service",
    "services.question_bank_service",
    "services.assessment_generation_service",
    "services.assessment_service",
    "routers.assessment_generation_router",
    "utils.jwt_handler",
)


@contextlib.contextmanager
def _patch_sys_modules_keys(overrides: dict[str, types.ModuleType]):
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


def _import_question_bank_stack():
    fake_db = _FakeDatabase()
    fake_db_mod = types.ModuleType("database.db")
    fake_db_mod.db = fake_db
    fake_pkg = types.ModuleType("database")
    fake_pkg.db = fake_db_mod

    with patch.dict(os.environ, {"JWT_SECRET": os.getenv("JWT_SECRET", "test_secret")}, clear=False), _patch_sys_modules_keys(
        {"database": fake_pkg, "database.db": fake_db_mod}
    ):
        for mod_name in _STACK_MODULES:
            sys.modules.pop(mod_name, None)

        import routers.assessment_generation_router as assessment_generation_router
        import services.ai_service as ai_service
        import services.ai_validation as ai_validation
        import services.assessment_generation_service as assessment_generation_service
        import services.assessment_service as assessment_service
        import services.ollama_service as ollama_service
        import services.question_bank_service as question_bank_service
        import utils.jwt_handler as jwt_handler

    return {
        "db": fake_db,
        "ollama_service": ollama_service,
        "ai_validation": ai_validation,
        "ai_service": ai_service,
        "question_bank_service": question_bank_service,
        "assessment_generation_service": assessment_generation_service,
        "assessment_service": assessment_service,
        "assessment_generation_router": assessment_generation_router,
        "jwt_handler": jwt_handler,
    }


class TestQuestionBankAndHybridAssessment(unittest.TestCase):
    def setUp(self):
        self.mods = _import_question_bank_stack()
        self.db = self.mods["db"]
        self.qb_svc = self.mods["question_bank_service"]
        self.assess_svc = self.mods["assessment_generation_service"]
        self.ollama_svc = self.mods["ollama_service"]
        self.val = self.mods["ai_validation"]

    def tearDown(self):
        self.qb_svc._REPLENISH_EXECUTOR.shutdown(wait=True)
        for mod_name in _STACK_MODULES:
            sys.modules.pop(mod_name, None)

    def test_seed_validation_coverage_and_idempotency(self):
        from scripts.validate_question_bank import validate_bank

        ok, summary = validate_bank(include_training_dataset=True)
        self.assertTrue(ok, summary["errors"])
        self.assertGreaterEqual(summary["total"], 830)
        self.assertGreaterEqual(summary["categories"]["Aptitude"], 100)
        self.assertGreaterEqual(summary["categories"]["Communication"], 100)
        for role, count in summary["roles_technical"].items():
            if role in self.qb_svc.SUPPORTED_CAREER_ROLES:
                self.assertGreaterEqual(count, 50, role)

        first = self.qb_svc.seed_question_bank(include_training_dataset=True)
        self.assertTrue(first["success"])
        self.assertEqual(first["skipped"], 0)
        self.assertEqual(first["inserted"], first["total_prepared"])
        self.assertIsNotNone(
            self.db["assessment_question_bank"].find_one({"question_id": "ds-c69d57398991"})
        )

        # Mark one record as human_reviewed and bump usage_count; repeat seed must preserve both and insert 0
        sample_doc = self.db["assessment_question_bank"].docs[0]
        sample_doc["review_status"] = "human_reviewed"
        sample_doc["usage_count"] = 7

        second = self.qb_svc.seed_question_bank(include_training_dataset=True)
        self.assertEqual(second["inserted"], 0)
        self.assertEqual(second["updated"], second["total_prepared"])
        self.assertEqual(sample_doc["review_status"], "human_reviewed")
        self.assertEqual(sample_doc["usage_count"], 7)

    def test_instant_retrieval_all_roles_no_ollama_and_public_contract(self):
        self.qb_svc.seed_question_bank(include_training_dataset=False)

        with patch("urllib.request.urlopen", side_effect=AssertionError("Live Ollama must not be called")):
            for role in self.qb_svc.SUPPORTED_CAREER_ROLES:
                res = self.assess_svc.generate_assessment_questions(
                    SimpleNamespace(role=role, description=f"{role} core skills"),
                    user_email="student@example.com",
                )
                self.assertTrue(res["success"], res)
                self.assertEqual(len(res["questions"]), 10)
                self.assertIsNone(self.val.validate_assessment_questions(res["questions"]))

                cats = {}
                for q in res["questions"]:
                    # Strict public contract: no internal metadata leaked
                    self.assertEqual(set(q.keys()), {"question", "options", "answer", "category"})
                    self.assertEqual(len(q["options"]), 4)
                    self.assertIn(q["answer"], q["options"])
                    cats[q["category"]] = cats.get(q["category"], 0) + 1
                self.assertEqual(cats, {"Technical": 4, "Aptitude": 3, "Communication": 3})

    def test_shuffling_preserves_exact_answer_mapping(self):
        # Single curated doc per category test to isolate option shuffling & answer remapping
        self.qb_svc.seed_question_bank(include_training_dataset=False)
        curated_map = {
            d["question"]: d["options"][d["correctAnswerIndex"]]
            for d in self.db["assessment_question_bank"].docs
        }

        saw_non_zero_pos = False
        for run_idx in range(12):
            res = self.assess_svc.generate_assessment_questions(
                SimpleNamespace(role="Backend Developer", description="Python, FastAPI"),
                user_email=f"shuffle_{run_idx}@example.com",
            )
            self.assertTrue(res["success"])
            for q in res["questions"]:
                expected_answer = curated_map[q["question"]]
                self.assertEqual(q["answer"], expected_answer)
                self.assertIn(q["answer"], q["options"])
                if q["options"].index(q["answer"]) != 0:
                    saw_non_zero_pos = True
        self.assertTrue(saw_non_zero_pos)

    def test_avoids_repeating_recent_questions_for_same_student(self):
        self.qb_svc.seed_question_bank(include_training_dataset=False)

        first = self.assess_svc.generate_assessment_questions(
            SimpleNamespace(role="Backend Developer", description="Python"),
            user_email="repeat_guard@example.com",
        )
        second = self.assess_svc.generate_assessment_questions(
            SimpleNamespace(role="Backend Developer", description="Python"),
            user_email="repeat_guard@example.com",
        )
        self.assertTrue(first["success"])
        self.assertTrue(second["success"])

        first_qs = {q["question"] for q in first["questions"]}
        second_qs = {q["question"] for q in second["questions"]}
        # With 50 Backend Tech, 100 Aptitude, and 100 Communication questions, second run must have zero overlap
        self.assertEqual(first_qs & second_qs, set())

    def test_insufficient_inventory_and_mongodb_failure_use_curated_fallback(self):
        # 1. Empty MongoDB collection (no seed) -> seamless curated fallback without calling Ollama
        with patch("urllib.request.urlopen", side_effect=AssertionError("Must not call Ollama on empty DB")):
            empty_res = self.assess_svc.generate_assessment_questions(
                SimpleNamespace(role="Data Analyst", description="SQL, Power BI"),
                user_email="empty_db@example.com",
            )
        self.assertTrue(empty_res["success"])
        self.assertEqual(len(empty_res["questions"]), 10)
        self.assertIsNone(self.val.validate_assessment_questions(empty_res["questions"]))

        # 2. Custom niche role falls back smoothly with keyword relevance
        custom_res = self.assess_svc.generate_assessment_questions(
            SimpleNamespace(role="Rust Systems Developer", description="APIs, memory safety, Linux, Docker"),
        )
        self.assertTrue(custom_res["success"])
        self.assertEqual(len(custom_res["questions"]), 10)

        # 3. MongoDB query raises exception -> still delivers curated fallback cleanly
        broken_coll = SimpleNamespace(
            find_one=lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("MongoDB network down")),
            docs=[],
        )
        with patch.object(self.qb_svc, "question_bank_collection", broken_coll):
            mongo_err_res = self.assess_svc.generate_assessment_questions(
                SimpleNamespace(role="Cloud Engineer", description="AWS"),
                user_email="mongo_down@example.com",
            )
        self.assertTrue(mongo_err_res["success"])
        self.assertEqual(len(mongo_err_res["questions"]), 10)

    def test_cuda_and_ollama_offline_cooldown_and_retrieval_immunity(self):
        self.qb_svc.seed_question_bank(include_training_dataset=False)

        cuda_err = urllib.error.HTTPError(
            url="http://localhost:11434/api/chat",
            code=500,
            msg="Internal Server Error",
            hdrs=None,
            fp=io.BytesIO(
                b'{"error":"CUDA error: shared object initialization failed; llama-server process has terminated exit status 0xc0000409"}'
            ),
        )
        with patch("urllib.request.urlopen", side_effect=cuda_err) as mocked_url:
            ai_res = self.assess_svc.generate_assessment_questions_with_ai(
                SimpleNamespace(role="Backend Developer", description="Python")
            )
            # Must fail immediately without splitting batches or retrying repeatedly
            self.assertFalse(ai_res["success"])
            self.assertEqual(mocked_url.call_count, 1)

            cooldown = self.ollama_svc.get_ollama_cooldown_status()
            self.assertTrue(cooldown["active"])
            self.assertEqual(cooldown["reason"], "cuda_error")

            # Subsequent call while in CUDA cooldown skips hitting Ollama completely
            replenish_res = self.qb_svc.replenish_question_bank_batch(
                "Backend Developer",
                "Python",
                "Technical",
                count=2,
            )
            self.assertFalse(replenish_res["success"])
            self.assertIn("cooldown", replenish_res["message"].lower())
            self.assertEqual(mocked_url.call_count, 1)

        # Normal question-bank assessment retrieval stays 100% operational during Ollama crash/cooldown
        retrieval_res = self.assess_svc.generate_assessment_questions(
            SimpleNamespace(role="Backend Developer", description="Python"),
            user_email="cuda_safe@example.com",
        )
        self.assertTrue(retrieval_res["success"])
        self.assertEqual(len(retrieval_res["questions"]), 10)

    def test_background_replenishment_stores_valid_synthetic_items_and_rejects_dups(self):
        self.qb_svc.seed_question_bank(include_training_dataset=False)
        existing_sample = self.db["assessment_question_bank"].docs[0]

        new_items = [
            {
                "question": existing_sample["question"],  # duplicate of existing DB question
                "options": ["One", "Two", "Three", "Four"],
                "correctAnswerIndex": 0,
                "category": "Technical",
            },
            {
                "question": "How does FastAPI BackgroundTasks differ from a durable Redis worker queue?",
                "options": [
                    "BackgroundTasks runs in-process after response without crash recovery",
                    "Redis skips HTTP",
                    "BackgroundTasks requires Kubernetes",
                    "Redis runs inside CSS",
                ],
                "correctAnswerIndex": 0,
                "category": "Technical",
            },
        ]
        with patch.object(
            self.assess_svc,
            "ask_gemini",
            return_value=json.dumps(new_items),
        ) as mocked_ask:
            res = self.qb_svc.replenish_question_bank_batch(
                "Frontend Developer",
                "React",
                "Technical",
                count=2,
            )

        self.assertTrue(res["success"])
        self.assertEqual(res["inserted"], 1)  # Duplicate rejected, 1 new item stored
        self.assertEqual(mocked_ask.call_args.kwargs["priority"], self.ollama_svc.PRIORITY_BACKGROUND)
        inserted_doc = self.db["assessment_question_bank"].find_one(
            {"question": "How does FastAPI BackgroundTasks differ from a durable Redis worker queue?"}
        )
        self.assertIsNotNone(inserted_doc)
        self.assertEqual(inserted_doc["source"], "ollama_ai_generated")
        self.assertEqual(inserted_doc["review_status"], "synthetic_needs_human_review")

    def test_router_identifies_authenticated_jwt_student_and_scoring_compat(self):
        self.qb_svc.seed_question_bank(include_training_dataset=False)
        router = self.mods["assessment_generation_router"]
        jwt_mod = self.mods["jwt_handler"]
        assess_submit = self.mods["assessment_service"]

        token = jwt_mod.create_access_token({"email": "Alice@Example.com"})
        resolved = router._optional_student_email(SimpleNamespace(credentials=token))
        self.assertEqual(resolved, "alice@example.com")

        res = router.generate_questions(
            SimpleNamespace(role="Backend Developer", description="Python", user_email=None),
            student_email=resolved,
        )
        self.assertTrue(res["success"])
        self.assertEqual(len(res["questions"]), 10)
        history_doc = self.db["assessment_question_history"].find_one({"user_email": "alice@example.com"})
        self.assertIsNotNone(history_doc)
        self.assertEqual(len(history_doc["recent_question_ids"]), 10)

        # Verify existing assessment scoring submission schema remains unchanged
        sub = assess_submit.submit_assessment(
            SimpleNamespace(user_email="alice@example.com", score=80, level="Intermediate")
        )
        self.assertEqual(sub, {"success": True, "level": "Intermediate", "score": 80})

    def test_assessment_timer_and_frontend_contract_preserved(self):
        tsx = (FRONTEND_DIR / "src" / "pages" / "AssessmentTest.tsx").read_text(encoding="utf-8")
        ctx_tsx = (FRONTEND_DIR / "src" / "context" / "AppContext.tsx").read_text(encoding="utf-8")
        api_ts = (FRONTEND_DIR / "src" / "services" / "api.ts").read_text(encoding="utf-8")
        self.assertIn("const ASSESSMENT_DURATION_SECONDS = 300;", tsx)
        self.assertIn("questions.length !== 10", tsx)
        self.assertIn("Math.round((correctCount / questions.length) * 100)", tsx)
        self.assertIn("submittingRef.current", tsx)
        self.assertIn("autoSubmittedOnTimeoutRef.current", tsx)
        self.assertIn("skipSubmit: alreadySavedSameLevel", tsx)
        self.assertIn("continuingRef.current", tsx)
        self.assertIn("submitError", tsx)
        self.assertIn("levelUpdateInFlightRef.current", ctx_tsx)
        self.assertIn("submitAssessmentInFlight", api_ts)

    def test_inmemory_collection_upsert_insert_and_update(self):
        coll = self.db["upsert_check"]

        # upsert=False with no match must NOT insert
        r_no_upsert = coll.update_one({"user_email": "u1@example.com"}, {"$set": {"score": 50}}, upsert=False)
        self.assertEqual(r_no_upsert.matched_count, 0)
        self.assertIsNone(r_no_upsert.upserted_id)
        self.assertEqual(len(coll.docs), 0)

        # upsert=True with no match must insert once
        r_ins = coll.update_one(
            {"user_email": "u1@example.com"},
            {"$set": {"user_email": "u1@example.com", "score": 70, "level": "Intermediate"}},
            upsert=True,
        )
        self.assertEqual(r_ins.matched_count, 0)
        self.assertIsNotNone(r_ins.upserted_id)
        self.assertEqual(len(coll.docs), 1)
        self.assertEqual(coll.docs[0]["score"], 70)

        # upsert=True with existing match must update without duplicating
        r_upd = coll.update_one(
            {"user_email": "u1@example.com"},
            {"$set": {"user_email": "u1@example.com", "score": 90, "level": "Advanced"}},
            upsert=True,
        )
        self.assertEqual(r_upd.matched_count, 1)
        self.assertEqual(r_upd.modified_count, 1)
        self.assertIsNone(r_upd.upserted_id)
        self.assertEqual(len(coll.docs), 1)
        self.assertEqual(coll.docs[0]["score"], 90)
        self.assertEqual(coll.docs[0]["level"], "Advanced")

    def test_no_sensitive_auth_or_assessment_debug_logs(self):
        auth_text = (BACKEND_DIR / "services" / "auth_service.py").read_text(encoding="utf-8")
        dash_text = (BACKEND_DIR / "services" / "dashboard_service.py").read_text(encoding="utf-8")
        self.assertNotIn("LOGIN USER", auth_text)
        self.assertNotIn("CREATING USER", auth_text)
        self.assertNotIn("USER INSERTED", auth_text)
        self.assertNotIn("ASSESSMENT DATA", dash_text)

    def test_retrieval_latency_performance_under_3_seconds(self):
        self.qb_svc.seed_question_bank(include_training_dataset=False)
        latencies_ms: list[float] = []

        for idx in range(20):
            role = self.qb_svc.SUPPORTED_CAREER_ROLES[idx % len(self.qb_svc.SUPPORTED_CAREER_ROLES)]
            t0 = time.perf_counter()
            res = self.assess_svc.generate_assessment_questions(
                SimpleNamespace(role=role, description=role),
                user_email=f"perf_{idx % 4}@example.com",
            )
            dt_ms = (time.perf_counter() - t0) * 1000.0
            self.assertTrue(res["success"])
            self.assertEqual(len(res["questions"]), 10)
            latencies_ms.append(dt_ms)

        avg_ms = statistics.mean(latencies_ms)
        min_ms = min(latencies_ms)
        max_ms = max(latencies_ms)
        print(
            f"[Performance] 20 assessment retrievals: min={min_ms:.2f}ms, avg={avg_ms:.2f}ms, max={max_ms:.2f}ms"
        )
        self.assertLess(max_ms, 3000.0)


if __name__ == "__main__":
    unittest.main()
