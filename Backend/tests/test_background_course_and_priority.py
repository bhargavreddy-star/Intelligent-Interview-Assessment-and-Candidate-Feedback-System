"""Unit tests for background course generation, job status/recovery, isolation, and Ollama priority."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests.test_ai_validation_and_tasks import _FakeDatabase, _FakeHTTPResponse, _valid_course  # noqa: E402


# Pre-load FastAPI/Starlette exception classes before patch.dict(sys.modules, ...)
# so module isolation never reloads them with a different HTTPException class identity.
from fastapi import HTTPException as FastAPIInitHTTPException
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException


_APP_MODULES = (
    "services.ollama_service",
    "services.ai_validation",
    "services.ai_service",
    "services.question_bank_service",
    "services.assessment_generation_service",
    "services.course_service",
    "services.career_service",
    "services.dashboard_service",
    "routers.course_router",
    "routers.career_router",
    "routers.dashboard_router",
    "dependencies.auth_dependency",
    "utils.jwt_handler",
)


@contextlib.contextmanager
def _patch_sys_modules_keys(overrides: dict[str, types.ModuleType]):
    """Replace only the specified sys.modules keys without evicting third-party packages."""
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


def _import_course_stack():
    fake_db = _FakeDatabase()
    fake_db_mod = types.ModuleType("database.db")
    fake_db_mod.db = fake_db
    fake_pkg = types.ModuleType("database")
    fake_pkg.db = fake_db_mod

    with patch.dict(os.environ, {"JWT_SECRET": os.getenv("JWT_SECRET", "test_secret")}, clear=False), _patch_sys_modules_keys(
        {"database": fake_pkg, "database.db": fake_db_mod}
    ):
        for mod_name in _APP_MODULES:
            sys.modules.pop(mod_name, None)

        import dependencies.auth_dependency as auth_dependency
        import routers.career_router as career_router
        import routers.course_router as course_router
        import routers.dashboard_router as dashboard_router
        import services.ai_service as ai_service
        import services.ai_validation as ai_validation
        import services.assessment_generation_service as assessment_generation_service
        import services.career_service as career_service
        import services.course_service as course_service
        import services.ollama_service as ollama_service
        import utils.jwt_handler as jwt_handler

    return {
        "db": fake_db,
        "ollama_service": ollama_service,
        "ai_validation": ai_validation,
        "ai_service": ai_service,
        "assessment_generation_service": assessment_generation_service,
        "career_service": career_service,
        "course_service": course_service,
        "course_router": course_router,
        "career_router": career_router,
        "dashboard_router": dashboard_router,
        "auth_dependency": auth_dependency,
        "jwt_handler": jwt_handler,
    }


class TestBackgroundCourseGeneration(unittest.TestCase):
    def setUp(self):
        self.mods = _import_course_stack()
        self.db = self.mods["db"]
        self.course_svc = self.mods["course_service"]
        self.router = self.mods["course_router"]

    def tearDown(self):
        self.course_svc._COURSE_EXECUTOR.shutdown(wait=True)
        for mod_name in _APP_MODULES:
            sys.modules.pop(mod_name, None)

    def _wait_for_terminal_status(
        self,
        email: str,
        timeout: float = 3.0,
        expected_job_id: str | None = None,
    ) -> dict:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            st = self.course_svc.get_course_generation_status(email)
            if (
                (expected_job_id is None or st.get("job_id") == expected_job_id)
                and st["status"] in ("completed", "failed")
            ):
                return st
            time.sleep(0.02)
        return self.course_svc.get_course_generation_status(email)

    def test_start_returns_promptly_and_completes_background_job(self):
        valid_modules = _valid_course()
        gate_event = threading.Event()

        def fake_ask(_prompt, **kwargs):
            gate_event.wait(timeout=1.0)
            idx = fake_ask.calls
            fake_ask.calls += 1
            return json.dumps(valid_modules[idx])

        fake_ask.calls = 0

        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc, "ask_gemini", side_effect=fake_ask
        ):
            t0 = time.perf_counter()
            ack = self.router.generate(
                SimpleNamespace(user_email="alice@example.com", role="Backend Developer", force_retry=False),
                user={"email": "alice@example.com"},
            )
            elapsed = time.perf_counter() - t0

            self.assertTrue(ack["success"])
            self.assertEqual(ack["status"], "pending")
            self.assertLess(elapsed, 0.5)

            # Release background worker to finish 3 modules
            gate_event.set()
            final_status = self._wait_for_terminal_status("alice@example.com")

        self.assertEqual(final_status["status"], "completed")
        self.assertTrue(final_status["has_course"])
        course_res = self.router.get_course(user={"email": "alice@example.com"})
        self.assertTrue(course_res["success"])
        self.assertEqual(len(course_res["modules"]), 3)

    def test_duplicate_jobs_prevented_for_same_user_and_role(self):
        valid_modules = _valid_course()
        release_worker = threading.Event()

        def slow_ask(_prompt, **kwargs):
            release_worker.wait(timeout=2.0)
            idx = slow_ask.calls
            slow_ask.calls += 1
            return json.dumps(valid_modules[idx])

        slow_ask.calls = 0

        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc, "ask_gemini", side_effect=slow_ask
        ):
            first = self.course_svc.start_background_course_generation("bob@example.com", "Backend Developer")
            second = self.course_svc.start_background_course_generation("bob@example.com", "Backend Developer")

            self.assertTrue(first["success"])
            self.assertTrue(second["success"])
            self.assertEqual(first["job_id"], second["job_id"])

            release_worker.set()
            final_st = self._wait_for_terminal_status("bob@example.com")

        self.assertEqual(final_st["status"], "completed")
        self.assertEqual(slow_ask.calls, 3)  # Exactly 3 module calls total, never 6

    def test_failed_generation_updates_status_and_allows_retry(self):
        valid_modules = _valid_course()

        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc,
            "ask_gemini",
            return_value="AI Error: Ollama request timed out after 300s",
        ):
            first_ack = self.course_svc.start_background_course_generation(
                "carl@example.com",
                "Backend Developer",
            )
            self.assertTrue(first_ack["success"])
            failed_st = self._wait_for_terminal_status(
                "carl@example.com",
                expected_job_id=first_ack["job_id"],
            )

        self.assertEqual(failed_st["job_id"], first_ack["job_id"])
        self.assertEqual(failed_st["status"], "failed")
        self.assertFalse(failed_st["has_course"])
        self.assertIsNone(self.db["courses"].find_one({"user_email": "carl@example.com"}))

        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc,
            "ask_gemini",
            side_effect=[json.dumps(m) for m in valid_modules],
        ):
            retry_ack = self.course_svc.start_background_course_generation(
                "carl@example.com",
                "Backend Developer",
                force_retry=True,
            )
            self.assertTrue(retry_ack["success"])
            self.assertNotEqual(retry_ack["job_id"], first_ack["job_id"])
            done_st = self._wait_for_terminal_status(
                "carl@example.com",
                expected_job_id=retry_ack["job_id"],
            )

        self.assertEqual(done_st["job_id"], retry_ack["job_id"])
        self.assertEqual(done_st["status"], "completed")
        self.assertTrue(done_st["has_course"])

    def test_force_retry_while_worker_finishing_does_not_corrupt_new_job(self):
        valid_modules = _valid_course()
        old_entered = threading.Event()
        release_old = threading.Event()
        call_state = {"count": 0}

        def ask_sequence(_prompt, **_kwargs):
            call_state["count"] += 1
            if call_state["count"] == 1:
                old_entered.set()
                release_old.wait(timeout=2.0)
                return "AI Error: Ollama request timed out after 300s"
            idx = call_state["count"] - 2
            return json.dumps(valid_modules[idx])

        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc,
            "ask_gemini",
            side_effect=ask_sequence,
        ):
            first_ack = self.course_svc.start_background_course_generation(
                "hank@example.com",
                "Backend Developer",
            )
            self.assertTrue(old_entered.wait(timeout=1.0))

            retry_ack = self.course_svc.start_background_course_generation(
                "hank@example.com",
                "Backend Developer",
                force_retry=True,
            )
            self.assertTrue(retry_ack["success"])
            self.assertNotEqual(retry_ack["job_id"], first_ack["job_id"])

            release_old.set()
            final_st = self._wait_for_terminal_status(
                "hank@example.com",
                expected_job_id=retry_ack["job_id"],
            )
            self.course_svc._COURSE_EXECUTOR.submit(lambda: None).result(timeout=2.0)

        self.assertEqual(final_st["job_id"], retry_ack["job_id"])
        self.assertEqual(final_st["status"], "completed")
        self.assertTrue(final_st["has_course"])

    def test_background_course_logs_omit_email_and_use_job_id(self):
        import contextlib
        import io

        valid_modules = _valid_course()
        secret_email = "privacy.check@example.com"

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
                self.course_svc,
                "ask_gemini",
                return_value="AI Error: Ollama request timed out after 300s",
            ):
                fail_ack = self.course_svc.start_background_course_generation(
                    secret_email,
                    "Backend Developer",
                )
                self._wait_for_terminal_status(secret_email, expected_job_id=fail_ack["job_id"])

            with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
                self.course_svc,
                "ask_gemini",
                side_effect=[json.dumps(m) for m in valid_modules],
            ):
                ok_ack = self.course_svc.start_background_course_generation(
                    secret_email,
                    "Backend Developer",
                    force_retry=True,
                )
                self._wait_for_terminal_status(secret_email, expected_job_id=ok_ack["job_id"])
            self.course_svc._COURSE_EXECUTOR.submit(lambda: None).result(timeout=2.0)

        logs = buf.getvalue()
        self.assertIn(fail_ack["job_id"], logs)
        self.assertIn(ok_ack["job_id"], logs)
        self.assertNotIn(secret_email, logs)

    def test_interrupted_job_from_previous_process_recovers_to_failed(self):
        self.db["course_jobs"].insert_one(
            {
                "user_email": "dana@example.com",
                "role": "Data Analyst",
                "job_id": "stale-proc-job",
                "process_id": "99999-deadbeef",
                "status": "generating",
                "error": None,
            }
        )
        status = self.course_svc.get_course_generation_status("dana@example.com")
        self.assertEqual(status["status"], "failed")
        self.assertIn("interrupted", status["error"].lower())

        # Subsequent start recovers cleanly instead of blocking on stale generating state
        valid_modules = _valid_course()
        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc,
            "ask_gemini",
            side_effect=[json.dumps(m) for m in valid_modules],
        ):
            ack = self.course_svc.start_background_course_generation("dana@example.com", "Data Analyst")
            self.assertTrue(ack["success"])
            final_st = self._wait_for_terminal_status("dana@example.com")
        self.assertEqual(final_st["status"], "completed")

    def test_user_cannot_access_or_trigger_another_users_course_job(self):
        from fastapi.exceptions import HTTPException as FastAPIHTTPException
        from starlette.exceptions import HTTPException as StarletteHTTPException

        caught_exc = None
        try:
            self.router.generate(
                SimpleNamespace(user_email="victim@example.com", role="Backend Developer", force_retry=False),
                user={"email": "attacker@example.com"},
            )
        except (FastAPIHTTPException, StarletteHTTPException) as exc:
            caught_exc = exc

        self.assertIsNotNone(caught_exc, "Expected 403 HTTPException for cross-user generate request.")
        self.assertEqual(caught_exc.status_code, 403)
        self.assertEqual(self.db["course_jobs"].docs, [])

        self.db["course_jobs"].insert_one(
            {
                "user_email": "victim@example.com",
                "role": "AI Engineer",
                "job_id": "v-job",
                "process_id": self.course_svc._PROCESS_ID,
                "status": "completed",
                "error": None,
            }
        )
        self.db["courses"].insert_one(
            {
                "user_email": "victim@example.com",
                "role": "AI Engineer",
                "modules": _valid_course(),
            }
        )
        other_status = self.router.get_status(user={"email": "attacker@example.com"})
        self.assertEqual(other_status["status"], "not_started")
        self.assertFalse(other_status["has_course"])

        other_course = self.router.get_course(user={"email": "attacker@example.com"})
        self.assertFalse(other_course["success"])
        self.assertEqual(other_course["message"], "Course not found")

    def test_stale_career_result_never_overwrites_newly_selected_career(self):
        valid_modules = _valid_course()
        old_started = threading.Event()
        allow_old_finish = threading.Event()

        def controlled_ask(prompt, **kwargs):
            old_started.set()
            allow_old_finish.wait(timeout=2.0)
            if "Module 2 of 3" in prompt:
                return json.dumps(valid_modules[1])
            if "Module 3 of 3" in prompt:
                return json.dumps(valid_modules[2])
            return json.dumps(valid_modules[0])

        self.db["career_details"].insert_one(
            {"user_email": "eve@example.com", "job_role": "Backend Developer"}
        )

        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc, "ask_gemini", side_effect=controlled_ask
        ):
            self.course_svc.start_background_course_generation("eve@example.com", "Backend Developer")
            old_started.wait(timeout=1.0)

            # User switches career while old job is in-flight
            self.db["career_details"].update_one(
                {"user_email": "eve@example.com"},
                {"$set": {"job_role": "Frontend Developer"}},
            )
            new_ack = self.course_svc.start_background_course_generation("eve@example.com", "Frontend Developer")
            allow_old_finish.set()
            final_st = self._wait_for_terminal_status("eve@example.com")

        self.assertEqual(final_st["job_id"], new_ack["job_id"])
        saved_course = self.db["courses"].find_one({"user_email": "eve@example.com"})
        self.assertIsNotNone(saved_course)
        self.assertEqual(saved_course["role"], "Frontend Developer")

    def test_incomplete_course_is_rejected_in_background_worker(self):
        valid_modules = _valid_course()
        broken_mod = dict(valid_modules[2])
        broken_mod["topics"] = valid_modules[2]["topics"][:1]

        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc,
            "ask_gemini",
            side_effect=[
                json.dumps(valid_modules[0]),
                json.dumps(valid_modules[1]),
                json.dumps(broken_mod),
                json.dumps(broken_mod),
            ],
        ):
            self.course_svc.start_background_course_generation("frank@example.com", "Backend Developer")
            final_st = self._wait_for_terminal_status("frank@example.com")

        self.assertEqual(final_st["status"], "failed")
        self.assertFalse(final_st["has_course"])
        self.assertIsNone(self.db["courses"].find_one({"user_email": "frank@example.com"}))

    def test_ollama_priority_gate_prioritizes_interactive_over_background(self):
        ollama_svc = self.mods["ollama_service"]
        execution_order: list[str] = []
        first_bg_started = threading.Event()
        release_first_bg = threading.Event()

        def fake_urlopen(req, timeout=0):
            payload = json.loads(req.data.decode("utf-8"))
            tag = payload["messages"][0]["content"]
            execution_order.append(tag)
            if tag == "BG_1":
                first_bg_started.set()
                release_first_bg.wait(timeout=2.0)
            return _FakeHTTPResponse(json.dumps({"message": {"content": "OK"}, "done_reason": "stop"}))

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            t_bg1 = threading.Thread(
                target=ollama_svc.generate_chat_response,
                args=("BG_1",),
                kwargs={"priority": ollama_svc.PRIORITY_BACKGROUND, "timeout": 5},
            )
            t_bg1.start()
            self.assertTrue(first_bg_started.wait(timeout=1.0))

            # Queue a background request and an interactive request while BG_1 holds GPU
            t_bg2 = threading.Thread(
                target=ollama_svc.generate_chat_response,
                args=("BG_2",),
                kwargs={"priority": ollama_svc.PRIORITY_BACKGROUND, "timeout": 5},
            )
            t_int = threading.Thread(
                target=ollama_svc.generate_chat_response,
                args=("INTERACTIVE_1",),
                kwargs={"priority": ollama_svc.PRIORITY_INTERACTIVE, "timeout": 5},
            )
            t_bg2.start()
            time.sleep(0.03)
            t_int.start()
            time.sleep(0.03)

            release_first_bg.set()
            t_bg1.join(timeout=2.0)
            t_int.join(timeout=2.0)
            t_bg2.join(timeout=2.0)

        self.assertEqual(execution_order, ["BG_1", "INTERACTIVE_1", "BG_2"])

    def test_background_course_defers_for_active_assessment_session(self):
        ollama_svc = self.mods["ollama_service"]
        assess_svc = self.mods["assessment_generation_service"]
        valid_modules = _valid_course()
        events: list[str] = []
        session_entered = threading.Event()
        release_assessment = threading.Event()

        def fake_assess_urlopen(req, timeout=0):
            payload = json.loads(req.data.decode("utf-8"))
            content = payload["messages"][0]["content"]
            if "Create Module" in content:
                events.append("course_module")
                idx = 0 if "Module 1" in content else (1 if "Module 2" in content else 2)
                return _FakeHTTPResponse(
                    json.dumps({"message": {"content": json.dumps(valid_modules[idx])}, "done_reason": "stop"})
                )

            events.append("assessment_call")
            if len([e for e in events if e == "assessment_call"]) == 1:
                session_entered.set()
                release_assessment.wait(timeout=2.0)

            if "Technical" in content:
                cat = "Technical"
                count = 2
            elif "Aptitude" in content:
                cat = "Aptitude"
                count = 3
            else:
                cat = "Communication"
                count = 3
            n_prev = len([e for e in events if e == "assessment_call"])
            items = [
                {
                    "question": f"{cat} Q{n_prev}_{i}?",
                    "options": ["Choice A", "Choice B", "Choice C", "Choice D"],
                    "correctAnswerIndex": i % 4,
                    "category": cat,
                }
                for i in range(count)
            ]
            return _FakeHTTPResponse(json.dumps({"message": {"content": json.dumps(items)}, "done_reason": "stop"}))

        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch(
            "urllib.request.urlopen", side_effect=fake_assess_urlopen
        ):
            t_assess = threading.Thread(
                target=assess_svc.generate_assessment_questions_with_ai,
                args=(SimpleNamespace(role="Backend Developer", description="Python"),),
            )
            t_assess.start()
            self.assertTrue(session_entered.wait(timeout=1.0))

            # Start background course while assessment session is active
            self.course_svc.start_background_course_generation("gina@example.com", "Backend Developer")
            time.sleep(0.05)

            # Release assessment; all 4 assessment calls must finish before any course module runs
            release_assessment.set()
            t_assess.join(timeout=3.0)
            final_st = self._wait_for_terminal_status("gina@example.com")

        self.assertEqual(final_st["status"], "completed")
        self.assertEqual(events[:4], ["assessment_call", "assessment_call", "assessment_call", "assessment_call"])
        self.assertEqual(events[4:], ["course_module", "course_module", "course_module"])

    def test_jwt_ownership_career_selection_course_status_and_retrieval(self):
        auth_dep = self.mods["auth_dependency"]
        jwt_mod = self.mods["jwt_handler"]
        career_router = self.mods["career_router"]
        from schemas.career_schema import CareerRequest
        from schemas.course_schema import CourseRequest

        self.assertIs(FastAPIInitHTTPException, FastAPIHTTPException)
        self.assertIs(auth_dep.HTTPException, FastAPIHTTPException)

        # 1a. Missing credentials rejected independently with HTTP 401
        with self.assertRaises((FastAPIHTTPException, StarletteHTTPException)) as missing_ctx:
            auth_dep.get_current_user(None)
        self.assertEqual(missing_ctx.exception.status_code, 401)

        with self.assertRaises((FastAPIHTTPException, StarletteHTTPException)) as empty_ctx:
            auth_dep.get_current_user(SimpleNamespace(credentials=""))
        self.assertEqual(empty_ctx.exception.status_code, 401)

        # 1b. Invalid JWT credentials rejected independently with HTTP 401
        with self.assertRaises((FastAPIHTTPException, StarletteHTTPException)) as invalid_ctx:
            auth_dep.get_current_user(SimpleNamespace(credentials="invalid.jwt.token"))
        self.assertEqual(invalid_ctx.exception.status_code, 401)

        # 2. Valid JWT authenticates user, career selection + course generation + polling + retrieval succeed
        token = jwt_mod.create_access_token({"email": "Alice@Example.com"})
        jwt_user = auth_dep.get_current_user(SimpleNamespace(credentials=token))
        self.assertEqual(jwt_user["email"], "Alice@Example.com")

        save_res = career_router.save(
            CareerRequest(
                user_email="  ALICE@example.com ",
                job_role="Backend Developer",
                description="Python, FastAPI",
                interview_time="30",
            ),
            user=jwt_user,
        )
        self.assertTrue(save_res["success"])

        valid_modules = _valid_course()
        with patch.dict(os.environ, {"COURSE_BG_INITIAL_DEFER_SECONDS": "0"}, clear=False), patch.object(
            self.course_svc, "ask_gemini", side_effect=[json.dumps(m) for m in valid_modules]
        ):
            # Also verify user_email=None defaults safely to JWT email
            ack = self.router.generate(
                CourseRequest(user_email=None, role="Backend Developer"),
                user=jwt_user,
            )
            self.assertTrue(ack["success"])
            final_st = self._wait_for_terminal_status("alice@example.com", expected_job_id=ack["job_id"])

        self.assertEqual(final_st["status"], "completed")
        status_res = self.router.get_status(user=jwt_user)
        self.assertEqual(status_res["status"], "completed")
        self.assertTrue(status_res["has_course"])
        course_res = self.router.get_course(user=jwt_user)
        self.assertTrue(course_res["success"])
        self.assertEqual(len(course_res["modules"]), 3)

        # 3. Genuine cross-user career save and course generation remain rejected with HTTP 403
        with self.assertRaises((FastAPIHTTPException, StarletteHTTPException)) as career_403_ctx:
            career_router.save(
                CareerRequest(
                    user_email="other@example.com",
                    job_role="Frontend Developer",
                    description="React",
                    interview_time="30",
                ),
                user=jwt_user,
            )
        self.assertEqual(career_403_ctx.exception.status_code, 403)

        with self.assertRaises((FastAPIHTTPException, StarletteHTTPException)) as course_403_ctx:
            self.router.generate(
                CourseRequest(user_email="other@example.com", role="Frontend Developer"),
                user=jwt_user,
            )
        self.assertEqual(course_403_ctx.exception.status_code, 403)

    def test_repeated_course_stack_imports_preserve_jose_cryptography_and_fastapi_identities(self):
        from cryptography.hazmat.primitives import hashes

        reimported = _import_course_stack()
        try:
            jwt_mod = reimported["jwt_handler"]
            auth_dep = reimported["auth_dependency"]

            self.assertIsInstance(hashes.SHA256(), hashes.HashAlgorithm)
            self.assertIs(auth_dep.HTTPException, FastAPIHTTPException)

            token = jwt_mod.create_access_token({"email": "isolated@example.com"})
            payload = auth_dep.get_current_user(SimpleNamespace(credentials=token))
            self.assertEqual(payload["email"], "isolated@example.com")
            self.assertEqual(payload["type"], "access_token")
        finally:
            reimported["course_service"]._COURSE_EXECUTOR.shutdown(wait=True)

    def test_dashboard_router_does_not_print_jwt_pii(self):
        dashboard_text = (BACKEND_DIR / "routers" / "dashboard_router.py").read_text(encoding="utf-8")
        self.assertNotIn("JWT USER", dashboard_text)
        self.assertNotIn("JWT EMAIL", dashboard_text)


if __name__ == "__main__":
    unittest.main()
