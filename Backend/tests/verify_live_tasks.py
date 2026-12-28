"""Standalone diagnostic live verification runner for all 7 AI tasks (or a subset).

Run all 7 live tasks from project root:
    Backend\\venv\\Scripts\\python.exe Backend\\tests\\verify_live_tasks.py

Run assessment generation 3 times sequentially with full batch/token diagnostics:
    Backend\\venv\\Scripts\\python.exe Backend\\tests\\verify_live_tasks.py --tasks assessment_generate --repeat 3
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import types
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests.test_ai_validation_and_tasks import _FakeDatabase  # noqa: E402

ALL_TASKS = (
    "interview_start",
    "interview_next",
    "interview_eval",
    "assessment_generate",
    "topic_content",
    "topic_weak_areas",
    "course_generate",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify live Ollama AI tasks with diagnostics.")
    parser.add_argument(
        "--tasks",
        nargs="+",
        choices=ALL_TASKS,
        default=list(ALL_TASKS),
        help="Subset of AI tasks to run (defaults to all 7).",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="Number of sequential runs to execute for the selected tasks.",
    )
    args = parser.parse_args(argv)
    selected = list(dict.fromkeys(args.tasks))
    repeat_count = max(1, args.repeat)

    fake_db = _FakeDatabase()
    fake_db_mod = types.ModuleType("database.db")
    fake_db_mod.db = fake_db
    fake_pkg = types.ModuleType("database")
    fake_pkg.db = fake_db_mod

    with patch.dict(sys.modules, {"database": fake_pkg, "database.db": fake_db_mod}):
        import services.ai_validation as ai_validation
        import services.assessment_generation_service as assess_svc
        import services.course_service as course_svc
        import services.interview_service as interview_svc
        import services.ollama_service as ollama_svc
        import services.topic_assessment_service as ta_svc

    health = ollama_svc.check_ollama_health()
    print("Ollama health:", json.dumps(health, indent=2))
    if not health.get("ok") or not health.get("model_available"):
        print("ERROR: Ollama or configured model is unavailable.")
        return 1

    fake_db["career_details"].insert_one({"user_email": "live@example.com", "job_role": "Backend Developer"})
    fake_db["assessments"].insert_one({"user_email": "live@example.com", "level": "Intermediate"})

    all_runs_ok = True

    for run_idx in range(1, repeat_count + 1):
        if repeat_count > 1:
            print(f"\n================ RUN {run_idx}/{repeat_count} ================")

        results: list[tuple[str, bool, float, str]] = []
        start_res_holder: dict = {}

        def run_step(name: str, fn):
            t0 = time.perf_counter()
            ok, detail = fn()
            dt = time.perf_counter() - t0
            meta = ollama_svc.get_last_response_meta()
            meta_info = (
                f" | tokens(in={meta.get('prompt_eval_count')}, out={meta.get('eval_count')}, "
                f"done={meta.get('done_reason')})"
                if meta
                else ""
            )
            results.append((name, ok, dt, detail))
            status = "PASS" if ok else "FAIL"
            print(f"[{status}] {name} ({dt:.2f}s{meta_info}) -> {detail}")
            return ok

        def task_interview_start():
            res = interview_svc.start_interview(SimpleNamespace(user_email="live@example.com"))
            start_res_holder["res"] = res
            if not res.get("success"):
                return False, res.get("message", "")
            q = res.get("question", "")
            val_err = ai_validation.validate_interview_question_text(q)
            if val_err is not None:
                return False, f"Invalid interview_start question ({val_err}): {q!r}"
            meta = ollama_svc.get_last_response_meta()
            if meta.get("done_reason") == "length":
                return False, f"interview_start truncated (done_reason=length): {q!r}"
            return True, q

        def task_interview_next():
            first_q = start_res_holder.get("res", {}).get("question", "What is a REST API?")
            q = interview_svc.generate_question(
                "Backend Developer",
                "Intermediate",
                [first_q],
                last_answer="Connection pooling reuses open DB connections and avoids TCP handshake overhead.",
            )
            if not q:
                return False, "None returned"
            asked_norm = {ai_validation.normalize_question_text(first_q)}
            val_err = ai_validation.validate_interview_question_text(q, existing_questions=asked_norm)
            if val_err is not None:
                return False, f"Invalid interview_next question ({val_err}): {q!r}"
            meta = ollama_svc.get_last_response_meta()
            if meta.get("done_reason") == "length":
                return False, f"interview_next truncated (done_reason=length): {q!r}"
            return True, q

        def task_interview_eval():
            interview_id = start_res_holder.get("res", {}).get("interview_id")
            if not interview_id:
                seeded = fake_db["interviews"].insert_one(
                    {
                        "user_email": "live@example.com",
                        "role": "Backend Developer",
                        "level": "Intermediate",
                        "status": "started",
                        "started_at": datetime.utcnow() - timedelta(seconds=15),
                        "current_question": 0,
                        "total_questions": 1,
                        "questions": [
                            {
                                "id": 1,
                                "question": "How do you prevent slow queries in REST APIs?",
                                "answer": "",
                                "score": 0,
                                "feedback": "",
                            }
                        ],
                    }
                )
                interview_id = seeded.inserted_id
            else:
                doc = fake_db["interviews"].docs[0]
                doc["total_questions"] = 1
                doc["started_at"] = datetime.utcnow() - timedelta(seconds=15)

            res = interview_svc.submit_answer(
                SimpleNamespace(
                    interview_id=interview_id,
                    answer=(
                        "A REST API uses HTTP methods and status codes over stateless requests, "
                        "while connection pooling and database indexes prevent latency spikes."
                    ),
                )
            )
            if not res.get("success"):
                return False, res.get("message", "")
            summary = (
                f"overall={res['overall_score']} (0-10), "
                f"tech={res['technical_score']}, comm={res['communication_score']}, "
                f"conf={res['confidence_score']}, ps={res['problem_solving_score']}"
            )
            return True, summary

        def task_assessment_generate():
            diagnostics: list[dict] = []
            t_start = time.perf_counter()
            res = assess_svc.generate_assessment_questions(
                SimpleNamespace(
                    role="Backend Developer",
                    description="APIs, Databases, Authentication, FastAPI, Python, Scalability",
                ),
                diagnostics_out=diagnostics,
            )
            total_dt = time.perf_counter() - t_start

            print("  Assessment Batch Diagnostics:")
            for step_idx, entry in enumerate(diagnostics, start=1):
                print(
                    f"    Step {step_idx} [{entry['category']}]: "
                    f"requested={entry['requested_count']} "
                    f"generated={entry['generated_count']} "
                    f"valid={entry['valid_count']} "
                    f"prompt_tokens={entry['prompt_tokens']} "
                    f"eval_tokens={entry['eval_tokens']} "
                    f"done_reason={entry['done_reason']} "
                    f"retry_reason={entry['retry_reason']} "
                    f"duration={entry['duration_seconds']:.2f}s"
                )

            if not res.get("success"):
                return False, f"total={total_dt:.2f}s error={res.get('message', '')}"

            questions = res["questions"]
            dist: dict[str, int] = {}
            for q in questions:
                cat = q["category"]
                dist[cat] = dist.get(cat, 0) + 1
            return True, f"questions={len(questions)}, distribution={dist}, total={total_dt:.2f}s"

        def task_topic_content():
            res = course_svc.generate_topic_content(SimpleNamespace(topic="JWT Authentication"))
            if not res.get("success"):
                return False, res.get("message", "")
            data = res["data"]
            return True, f"title={data['title']!r}, quiz_count={len(data['quiz'])}"

        def task_topic_weak_areas():
            res = ta_svc.submit_topic_assessment(
                SimpleNamespace(user_email=f"live_{run_idx}@example.com", topic="SQL Joins", score=4)
            )
            if not res.get("success"):
                return False, res.get("message", "")
            return True, f"weak_areas={res['weak_areas']}"

        def task_course_generate():
            res = course_svc.generate_course(
                SimpleNamespace(user_email="live@example.com", role="Backend Developer")
            )
            if not res.get("success"):
                return False, res.get("message", "")
            modules = res["modules"]
            topic_count = sum(len(m["topics"]) for m in modules)
            return True, f"modules={len(modules)}, topics={topic_count}"

        task_map = {
            "interview_start": ("1. interview_start", task_interview_start),
            "interview_next": ("2. interview_next", task_interview_next),
            "interview_eval": ("3. interview_eval", task_interview_eval),
            "assessment_generate": ("4. assessment_generate", task_assessment_generate),
            "topic_content": ("5. topic_content", task_topic_content),
            "topic_weak_areas": ("6. topic_weak_areas", task_topic_weak_areas),
            "course_generate": ("7. course_generate", task_course_generate),
        }

        for task_key in selected:
            label, fn = task_map[task_key]
            run_step(label, fn)

        passed = sum(1 for _, ok, _, _ in results if ok)
        print(f"RUN {run_idx} SUMMARY: {passed}/{len(results)} live tasks passed.")
        if passed != len(results):
            all_runs_ok = False

    return 0 if all_runs_ok else 1


if __name__ == "__main__":
    sys.exit(main())
