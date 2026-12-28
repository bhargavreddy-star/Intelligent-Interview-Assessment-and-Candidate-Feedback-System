from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
import threading
import time
from typing import Callable
import uuid

from database.db import db
from services.ai_service import ask_gemini
from services.ai_validation import (
    COURSE_GENERATE_SCHEMA,
    COURSE_MODULE_SCHEMA,
    TOPIC_CONTENT_SCHEMA,
    TOPIC_QUIZ_ITEM_SCHEMA,
    generate_validated_json,
    is_unrecoverable_ai_error,
    normalize_question_text,
    strip_markdown_fences,
    validate_and_convert_topic_quiz_item,
    validate_course_module,
    validate_course_modules,
    validate_topic_content,
)
from services.ollama_service import (
    PRIORITY_BACKGROUND,
    PRIORITY_INTERACTIVE,
    get_task_timeout,
    wait_for_interactive_ollama_idle,
)

courses_collection = db["courses"]
course_jobs_collection = db["course_jobs"]
career_collection = db["career_details"]

_PROCESS_ID = f"{os.getpid()}-{uuid.uuid4().hex[:8]}"
_JOBS_LOCK = threading.Lock()
_ACTIVE_JOBS: dict[str, dict[str, str]] = {}
_COURSE_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="course-bg")


def recover_interrupted_course_jobs() -> None:
    """Mark any pending/generating jobs from previous server processes as failed."""
    if hasattr(course_jobs_collection, "update_many"):
        try:
            course_jobs_collection.update_many(
                {
                    "status": {"$in": ["pending", "generating"]},
                    "process_id": {"$ne": _PROCESS_ID},
                },
                {
                    "$set": {
                        "status": "failed",
                        "error": "Course generation was interrupted by a server restart. Please retry.",
                        "updated_at": datetime.utcnow(),
                    }
                },
            )
        except Exception as exc:
            print("Course job recovery skipped:", type(exc).__name__)


recover_interrupted_course_jobs()


def _build_single_module_prompt(
    role: str,
    module_number: int,
    prior_modules: list[dict],
) -> str:
    prior_summary = ""
    if prior_modules:
        lines = []
        for mod in prior_modules:
            topic_titles = ", ".join(t["title"] for t in mod.get("topics", []))
            lines.append(f"- Module {mod['id']}: {mod['title']} (Topics: {topic_titles})")
        prior_summary = "\nAlready Covered Modules (DO NOT REPEAT THESE TOPICS):\n" + "\n".join(lines) + "\n"

    base_topic_id = module_number * 100
    return f"""
    Create Module {module_number} of 3 for a learning course on {role}.
    {prior_summary}
    Return ONLY valid raw JSON for ONE module object (not an array).

    Required JSON Structure:
    {{
        "id": {module_number},
        "title": "Module Name",
        "description": "Module description",
        "topics": [
        {{
            "id": {base_topic_id + 1},
            "title": "Topic Name",
            "description": "Short description",
            "content": "Detailed explanation",
            "examples": ["Example 1", "Example 2"],
            "notes": ["Important note 1", "Important note 2", "Important note 3"],
            "quiz": [
            {{
                "question": "Question",
                "options": ["Option A", "Option B", "Option C", "Option D"],
                "correctAnswer": 0
            }}
            ]
        }}
        ]
    }}

    MODULE REQUIREMENTS:
    - Module id must be {module_number}; topic ids {base_topic_id + 1}, {base_topic_id + 2}, {base_topic_id + 3}
    - Module title must be role-specific and distinct from prior modules
    - Module description maximum 25 words
    - Exactly 3 topics in this module
    - Each topic description maximum 15 words
    - Each topic content length: 150 to 200 words in beginner-friendly language with real-world usage and interview relevance
    - Exactly 2 examples per topic
    - Exactly 3 notes per topic
    - Exactly 3 quiz questions per topic, 4 options each, correctAnswer integer 0..3

    Return ONLY valid JSON.
    """


def _generate_course_by_modules(
    role: str,
    per_module_timeout: float,
    *,
    priority: int = PRIORITY_INTERACTIVE,
    should_cancel: Callable[[], bool] | None = None,
    yield_between_modules: bool = False,
) -> tuple[list[dict] | None, str | None, bool]:
    """Generate 3 course modules sequentially and validate the complete course."""
    modules: list[dict] = []

    for module_number in range(1, 4):
        if should_cancel is not None and should_cancel():
            return None, "Course job superseded by a newer career selection.", False

        if yield_between_modules and module_number > 1:
            # Yield between modules so interactive assessment/interview calls take priority
            time.sleep(0.05)
            wait_for_interactive_ollama_idle(timeout=per_module_timeout)
            if should_cancel is not None and should_cancel():
                return None, "Course job superseded by a newer career selection.", False

        mod_t0 = time.perf_counter()
        mod_prompt = _build_single_module_prompt(role, module_number, modules)
        mod, err_msg, is_json_err, _raw = generate_validated_json(
            ask_gemini,
            mod_prompt,
            validator=lambda data, num=module_number: validate_course_module(data, module_number=num),
            temperature=0.2,
            max_tokens=1800,
            num_ctx=4096,
            response_format=COURSE_MODULE_SCHEMA,
            timeout=per_module_timeout,
            priority=priority,
        )
        print(
            f"[Course] Module {module_number}/3 finished in {time.perf_counter() - mod_t0:.2f}s "
            f"(error={err_msg})"
        )
        if err_msg or mod is None:
            return None, err_msg or f"Module {module_number} generation failed", is_json_err
        modules.append(mod)

    full_err = validate_course_modules(modules)
    if full_err is not None:
        return None, full_err, False

    return modules, None, False


def _save_validated_course(user_email: str, role: str, modules: list[dict]) -> None:
    """Persist a validated 3-module course using the existing courses schema."""
    course = {
        "user_email": user_email,
        "role": role,
        "modules": modules,
    }
    existing_course = courses_collection.find_one({"user_email": user_email})
    if existing_course:
        courses_collection.update_one(
            {"user_email": user_email},
            {
                "$set": {
                    "role": role,
                    "modules": modules,
                }
            },
        )
    else:
        courses_collection.insert_one(course)


def _is_job_superseded(email: str, job_id: str, role: str) -> bool:
    with _JOBS_LOCK:
        active = _ACTIVE_JOBS.get(email)
        if active is None or active.get("job_id") != job_id:
            return True

    job_doc = course_jobs_collection.find_one({"user_email": email})
    if job_doc and job_doc.get("job_id") != job_id:
        return True

    career_doc = career_collection.find_one({"user_email": email})
    if career_doc:
        current_role = (career_doc.get("job_role") or "").strip().lower()
        if current_role and current_role != role.strip().lower():
            return True

    return False


def _reconcile_interrupted_job_locked(email: str, job_doc: dict | None) -> dict | None:
    if not job_doc:
        return None
    status = job_doc.get("status")
    if status not in ("pending", "generating"):
        return job_doc

    active = _ACTIVE_JOBS.get(email)
    is_live_here = (
        active is not None
        and active.get("job_id") == job_doc.get("job_id")
        and job_doc.get("process_id") == _PROCESS_ID
    )

    if is_live_here:
        return job_doc

    interrupted_msg = "Course generation was interrupted. Please retry."
    course_jobs_collection.update_one(
        {"user_email": email, "job_id": job_doc.get("job_id")},
        {
            "$set": {
                "status": "failed",
                "error": interrupted_msg,
                "updated_at": datetime.utcnow(),
            }
        },
    )
    updated = dict(job_doc)
    updated["status"] = "failed"
    updated["error"] = interrupted_msg
    return updated


def _reconcile_interrupted_job(email: str, job_doc: dict | None) -> dict | None:
    with _JOBS_LOCK:
        return _reconcile_interrupted_job_locked(email, job_doc)


def _finalize_background_job(
    email: str,
    job_id: str,
    role: str,
    *,
    status: str,
    error: str | None = None,
    modules: list[dict] | None = None,
) -> bool:
    """Atomically write terminal job status and clear _ACTIVE_JOBS unless superseded."""
    career_doc = career_collection.find_one({"user_email": email})
    if career_doc:
        current_role = (career_doc.get("job_role") or "").strip().lower()
        if current_role and current_role != role.strip().lower():
            return False

    with _JOBS_LOCK:
        active = _ACTIVE_JOBS.get(email)
        if active is None or active.get("job_id") != job_id:
            return False

        job_doc = course_jobs_collection.find_one({"user_email": email})
        if job_doc and job_doc.get("job_id") != job_id:
            return False

        if status == "completed":
            if modules is None:
                return False
            _save_validated_course(email, role, modules)

        course_jobs_collection.update_one(
            {"user_email": email, "job_id": job_id},
            {
                "$set": {
                    "status": status,
                    "error": error,
                    "updated_at": datetime.utcnow(),
                }
            },
        )
        _ACTIVE_JOBS.pop(email, None)
        return True


def _run_background_course_job(
    email: str,
    role: str,
    job_id: str,
    initial_defer_seconds: float,
) -> None:
    """Execute background course generation module-by-module with interactive yielding."""
    try:
        if initial_defer_seconds > 0:
            time.sleep(initial_defer_seconds)

        course_timeout = get_task_timeout("course_generate")
        per_module_timeout = max(180.0, course_timeout / 3.0)

        wait_for_interactive_ollama_idle(timeout=min(360.0, course_timeout))

        if _is_job_superseded(email, job_id, role):
            print(f"[Course BG] Job {job_id} superseded before start.")
            return

        with _JOBS_LOCK:
            active = _ACTIVE_JOBS.get(email)
            if active is None or active.get("job_id") != job_id:
                print(f"[Course BG] Job {job_id} superseded before start.")
                return
            course_jobs_collection.update_one(
                {"user_email": email, "job_id": job_id},
                {
                    "$set": {
                        "status": "generating",
                        "error": None,
                        "updated_at": datetime.utcnow(),
                    }
                },
            )

        modules, err_msg, is_json_error = _generate_course_by_modules(
            role,
            per_module_timeout,
            priority=PRIORITY_BACKGROUND,
            should_cancel=lambda: _is_job_superseded(email, job_id, role),
            yield_between_modules=True,
        )

        if _is_job_superseded(email, job_id, role):
            print(f"[Course BG] Discarding stale result for superseded job {job_id}.")
            return

        if err_msg or modules is None:
            readable_err = (
                "Invalid JSON returned by AI"
                if is_json_error
                else (err_msg or "Course generation failed.")
            )
            if _finalize_background_job(
                email,
                job_id,
                role,
                status="failed",
                error=readable_err,
            ):
                print(f"[Course BG] Job {job_id} failed: {readable_err}")
            else:
                print(f"[Course BG] Discarding stale failure for superseded job {job_id}.")
            return

        validation_err = validate_course_modules(modules)
        if validation_err is not None:
            if _finalize_background_job(
                email,
                job_id,
                role,
                status="failed",
                error=f"Invalid course generated by AI: {validation_err}",
            ):
                print(f"[Course BG] Job {job_id} failed validation: {validation_err}")
            else:
                print(f"[Course BG] Discarding stale validation failure for superseded job {job_id}.")
            return

        if _finalize_background_job(
            email,
            job_id,
            role,
            status="completed",
            error=None,
            modules=modules,
        ):
            print(f"[Course BG] Job {job_id} completed and saved 3 modules.")
        else:
            print(f"[Course BG] Discarding stale result for superseded job {job_id}.")
    except Exception as exc:
        if _finalize_background_job(
            email,
            job_id,
            role,
            status="failed",
            error=f"Course generation failed: {type(exc).__name__}",
        ):
            print(f"[Course BG] Job {job_id} failed: {type(exc).__name__}")
        else:
            print(f"[Course BG] Discarding error for superseded job {job_id}: {type(exc).__name__}")
    finally:
        with _JOBS_LOCK:
            active = _ACTIVE_JOBS.get(email)
            if active and active.get("job_id") == job_id:
                _ACTIVE_JOBS.pop(email, None)


def start_background_course_generation(
    user_email: str,
    role: str,
    *,
    force_retry: bool = False,
) -> dict:
    """Queue asynchronous background course generation without blocking caller."""
    email = (user_email or "").strip().lower()
    clean_role = (role or "").strip()

    if not email:
        return {"success": False, "message": "User email is required"}
    if not clean_role:
        return {"success": False, "message": "Role is required"}

    with _JOBS_LOCK:
        existing_job = _reconcile_interrupted_job_locked(
            email,
            course_jobs_collection.find_one({"user_email": email}),
        )
        active = _ACTIVE_JOBS.get(email)
        if not force_retry and active and active.get("role", "").strip().lower() == clean_role.lower():
            if existing_job is None or (
                existing_job.get("job_id") == active["job_id"]
                and existing_job.get("status") in ("pending", "generating")
            ):
                current_status = (
                    existing_job.get("status")
                    if existing_job and existing_job.get("job_id") == active["job_id"]
                    else "pending"
                )
                return {
                    "success": True,
                    "job_id": active["job_id"],
                    "role": clean_role,
                    "status": current_status if current_status in ("pending", "generating") else "generating",
                    "message": "Course generation already in progress.",
                }

        if not force_retry:
            existing_course = courses_collection.find_one({"user_email": email})
            if (
                existing_course
                and (existing_course.get("role") or "").strip().lower() == clean_role.lower()
                and validate_course_modules(existing_course.get("modules")) is None
                and (not existing_job or existing_job.get("status") == "completed")
            ):
                return {
                    "success": True,
                    "job_id": existing_job.get("job_id") if existing_job else None,
                    "role": clean_role,
                    "status": "completed",
                    "message": "Course already available.",
                }

        job_id = uuid.uuid4().hex
        now = datetime.utcnow()
        job_record = {
            "user_email": email,
            "role": clean_role,
            "job_id": job_id,
            "process_id": _PROCESS_ID,
            "status": "pending",
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
        _ACTIVE_JOBS[email] = {"job_id": job_id, "role": clean_role}

        if existing_job:
            course_jobs_collection.update_one(
                {"user_email": email},
                {"$set": job_record},
            )
        else:
            course_jobs_collection.insert_one(job_record)

    try:
        defer_sec = float((os.getenv("COURSE_BG_INITIAL_DEFER_SECONDS") or "1.5").strip())
    except ValueError:
        defer_sec = 1.5

    _COURSE_EXECUTOR.submit(
        _run_background_course_job,
        email,
        clean_role,
        job_id,
        max(0.0, defer_sec),
    )

    return {
        "success": True,
        "job_id": job_id,
        "role": clean_role,
        "status": "pending",
        "message": "Course generation started in background.",
    }


def get_course_generation_status(user_email: str) -> dict:
    """Return course generation job status strictly for the authenticated user."""
    email = (user_email or "").strip().lower()
    if not email:
        return {"success": False, "status": "not_started", "has_course": False, "message": "User email is required"}

    job = _reconcile_interrupted_job(
        email,
        course_jobs_collection.find_one({"user_email": email}),
    )
    course = courses_collection.find_one({"user_email": email})
    if not course and user_email != email:
        course = courses_collection.find_one({"user_email": user_email})

    has_valid_course = bool(
        course and validate_course_modules(course.get("modules")) is None
    )

    if job:
        status = job.get("status", "not_started")
        if status == "completed" and not has_valid_course:
            status = "failed"
        return {
            "success": True,
            "status": status,
            "role": job.get("role") or (course.get("role") if course else ""),
            "job_id": job.get("job_id"),
            "error": job.get("error"),
            "has_course": has_valid_course and status == "completed",
        }

    if has_valid_course:
        return {
            "success": True,
            "status": "completed",
            "role": course.get("role", ""),
            "job_id": None,
            "error": None,
            "has_course": True,
        }

    return {
        "success": True,
        "status": "not_started",
        "role": "",
        "job_id": None,
        "error": None,
        "has_course": False,
    }


def generate_course(data):

    role = data.role.strip()

    print("=" * 50)
    print("GENERATE COURSE CALLED")
    print("ROLE =", role)
    print("=" * 50)

    if not role:
        return {
            "success": False,
            "message": "Role is required"
        }

    prompt = f"""
    Create a complete learning course for {role}.

    Return ONLY valid raw JSON.

    STRICT RULES:

    - Do NOT return markdown
    - Do NOT return ```json
    - Do NOT return ```
    - Do NOT return explanations
    - Do NOT return comments
    - Response must start with [
    - Response must end with ]

    Required JSON Structure:

    [
    {{
        "id": 1,
        "title": "Module Name",
        "description": "Module description",
        "topics": [
        {{
            "id": 101,
            "title": "Topic Name",
            "description": "Short description",
            "content": "Detailed explanation",
            "examples": [
            "Example 1",
            "Example 2"
            ],
            "notes": [
            "Important note 1",
            "Important note 2",
            "Important note 3"
            ],
            "quiz": [
            {{
                "question": "Question",
                "options": [
                "Option A",
                "Option B",
                "Option C",
                "Option D"
                ],
                "correctAnswer": 0
            }}
            ]
        }}
        ]
    }}
    ]

    COURSE REQUIREMENTS:

    - Exactly 3 modules
    - Exactly 3 topics per module
    - Total 9 topics

    MODULE RULES:

    - Module title must be role-specific
    - Module description maximum 25 words

    TOPIC RULES:

    - Topic title must be practical and industry relevant
    - Topic description maximum 15 words

    CONTENT RULES:

    - Content length: 150 to 200 words only
    - Use simple beginner-friendly language
    - Explain concepts clearly
    - Include practical real-world usage
    - Include interview relevance
    - Include industry best practices
    - Avoid repeating information

    EXAMPLES RULES:

    - Exactly 2 examples
    - Practical and short
    - Real-world based

    NOTES RULES:

    - Exactly 3 notes
    - Important interview points
    - Short and concise

    QUIZ RULES:

    - Exactly 3 questions
    - Exactly 4 options per question
    - One correct answer
    - Questions should test understanding of the topic

    QUALITY RULES:

    - Generate content similar to:
    - GeeksforGeeks
    - MDN Docs
    - W3Schools
    - FreeCodeCamp

    - Generate complete response
    - Do not truncate output
    - Do not leave topics incomplete
    - Ensure JSON is valid and parsable
    - Keep total response below 15000 characters

    Return ONLY valid JSON.
    """
    print("GENERATING COURSE FOR =", data.user_email)

    course_t0 = time.perf_counter()
    course_timeout = get_task_timeout("course_generate")

    modules, error_msg, is_json_error, _raw_response = generate_validated_json(
        ask_gemini,
        prompt,
        validator=validate_course_modules,
        temperature=0.2,
        max_tokens=4500,
        num_ctx=8192,
        response_format=COURSE_GENERATE_SCHEMA,
        timeout=course_timeout,
    )

    if error_msg and not is_unrecoverable_ai_error(error_msg):
        print(
            f"[Course Fallback] Single-request generation failed after "
            f"{time.perf_counter() - course_t0:.2f}s ({error_msg}); "
            "switching to sequential module-by-module generation."
        )
        per_module_timeout = max(180.0, course_timeout / 3.0)
        modules, mod_err, mod_is_json = _generate_course_by_modules(
            role,
            per_module_timeout,
        )
        if mod_err is None and modules is not None:
            error_msg = None
        else:
            error_msg = mod_err or error_msg
            is_json_error = mod_is_json

    print(f"[Course] Total generation duration={time.perf_counter() - course_t0:.2f}s")

    if error_msg:
        if error_msg == "AI did not return a response" or error_msg.startswith("AI Error"):
            return {
                "success": False,
                "message": error_msg
            }
        if is_json_error:
            return {
                "success": False,
                "message": "Invalid JSON returned by AI"
            }
        return {
            "success": False,
            "message": f"Invalid course generated by AI: {error_msg}"
        }

    print("AI RESPONSE RECEIVED")
    print("MODULE COUNT =", len(modules))

    _save_validated_course(data.user_email, role, modules)
    print("COURSE SAVED SUCCESSFULLY")

    return {
        "success": True,
        "modules": modules
    }


def get_user_course(user_email):

    email = (user_email or "").strip().lower()
    course = courses_collection.find_one(
        {
            "user_email": email
        }
    )
    if not course and user_email != email:
        course = courses_collection.find_one(
            {
                "user_email": user_email
            }
        )

    print("COURSE FOUND =", course)

    if not course:
        return {
            "success": False,
            "message": "Course not found"
        }

    return {
        "success": True,
        "role": course.get("role"),
        "modules": course.get("modules", [])
    }


def _regenerate_topic_quiz_item(
    topic: str,
    existing_questions: set[str],
    avoid_list: list[str],
    timeout: float,
) -> dict | None:
    """Regenerate a single invalid topic quiz item using TOPIC_QUIZ_ITEM_SCHEMA."""
    avoid_hint = "; ".join(avoid_list[-4:])
    avoid_clause = f" Do NOT repeat: {avoid_hint}." if avoid_hint else ""
    base_prompt = (
        f"Generate 1 concise multiple-choice quiz question about {topic}.{avoid_clause}\n"
        'Return compact JSON object ONLY: '
        '{"question":"...","options":["...","...","...","..."],"correctAnswerIndex":1}\n'
        "Rules: 4 distinct meaningful non-empty options; correctAnswerIndex integer 0..3."
    )

    for attempt in range(2):
        call_meta: dict = {}
        raw = ask_gemini(
            base_prompt,
            temperature=0.25 if attempt == 0 else 0.4,
            max_tokens=300,
            num_ctx=4096,
            top_p=0.9,
            response_format=TOPIC_QUIZ_ITEM_SCHEMA,
            timeout=min(timeout, 120.0),
            metadata_out=call_meta,
        )
        if not raw or raw.startswith("AI Error") or call_meta.get("done_reason") == "length":
            continue
        try:
            parsed_item = json.loads(strip_markdown_fences(raw))
        except Exception:
            continue
        converted, err = validate_and_convert_topic_quiz_item(
            parsed_item,
            idx=len(existing_questions) + 1,
            existing_questions=existing_questions,
        )
        if err is None and converted is not None:
            return converted
    return None


def generate_topic_content(data):
    topic_name = (data.topic or "").strip()
    prompt = f"""
    Teach the topic: {topic_name}

    Return valid compact JSON only (no markdown, no explanations).

    {{
      "title": "{topic_name}",
      "content": "Concise technical explanation",
      "notes": ["Key note 1", "Key note 2"],
      "examples": ["Practical example 1"],
      "quiz": [
        {{
          "question": "Question text",
          "options": ["Choice 1", "Choice 2", "Choice 3", "Choice 4"],
          "correctAnswerIndex": 0
        }}
      ]
    }}

    Rules:
    - Each quiz question must have 4 distinct, meaningful, non-empty options.
    - Set correctAnswerIndex to the 0-based integer index (0, 1, 2, or 3) of the correct option.
    - Return JSON only.
    """

    timeout = get_task_timeout("topic_content")
    current_prompt = prompt
    last_err = None

    for attempt in range(2):
        call_meta: dict = {}
        raw = ask_gemini(
            current_prompt,
            temperature=0.1,
            max_tokens=1200,
            num_ctx=4096,
            top_p=0.9,
            response_format=TOPIC_CONTENT_SCHEMA,
            timeout=timeout,
            metadata_out=call_meta,
        )

        if not raw or not raw.strip():
            return {"success": False, "message": "AI did not return a response"}

        if raw.startswith("AI Error"):
            return {"success": False, "message": raw}

        if call_meta.get("done_reason") == "length":
            last_err = "Response truncated (done_reason=length)."
            if attempt == 0:
                current_prompt = (
                    f"{prompt}\n\nIMPORTANT: Keep content, notes, examples, and quiz options concise "
                    "so the full JSON completes cleanly."
                )
                continue
            return {"success": False, "message": f"Invalid topic content returned by AI: {last_err}"}

        try:
            parsed = json.loads(strip_markdown_fences(raw))
        except Exception as exc:
            last_err = f"Invalid JSON: {exc}"
            if attempt == 0:
                current_prompt = f"{prompt}\n\nIMPORTANT: Return ONLY valid JSON without markdown or extra text."
                continue
            return {"success": False, "message": "Invalid JSON returned by AI"}

        if not isinstance(parsed, dict):
            last_err = "Topic content must be a JSON object."
            continue

        title_ok = isinstance(parsed.get("title"), str) and bool(parsed["title"].strip())
        content_ok = isinstance(parsed.get("content"), str) and bool(parsed["content"].strip())
        notes_raw = parsed.get("notes")
        examples_raw = parsed.get("examples")
        notes_ok = isinstance(notes_raw, list) and len(notes_raw) >= 1 and all(
            isinstance(x, str) and x.strip() for x in notes_raw
        )
        examples_ok = isinstance(examples_raw, list) and len(examples_raw) >= 1 and all(
            isinstance(x, str) and x.strip() for x in examples_raw
        )
        quiz_raw = parsed.get("quiz")
        quiz_ok = isinstance(quiz_raw, list) and len(quiz_raw) >= 1

        if not (title_ok and content_ok and notes_ok and examples_ok and quiz_ok):
            last_err = "Missing or empty title, content, notes, examples, or quiz."
            if attempt == 0:
                current_prompt = (
                    f"{prompt}\n\nIMPORTANT: Ensure non-empty title, content, notes, examples, "
                    "and at least 1 quiz question."
                )
                continue
            return {"success": False, "message": f"Invalid topic content returned by AI: {last_err}"}

        # Preserve valid base fields and valid quiz items; regenerate only invalid quiz slots
        converted_quiz: list[dict] = []
        seen_q_norms: set[str] = set()
        avoid_questions: list[str] = []
        invalid_slots = 0

        for idx, q_item in enumerate(quiz_raw, start=1):
            converted_q, q_err = validate_and_convert_topic_quiz_item(
                q_item,
                idx=idx,
                existing_questions=seen_q_norms,
            )
            if q_err is None and converted_q is not None:
                converted_quiz.append(converted_q)
                seen_q_norms.add(normalize_question_text(converted_q["question"]))
                avoid_questions.append(converted_q["question"])
            else:
                invalid_slots += 1
                print(f"[TopicContent] Quiz item {idx} invalid ({q_err}); scheduling targeted replacement.")
                if isinstance(q_item, dict) and isinstance(q_item.get("question"), str):
                    avoid_questions.append(q_item["question"].strip())

        for _ in range(invalid_slots):
            replacement_q = _regenerate_topic_quiz_item(
                topic_name or parsed["title"].strip(),
                seen_q_norms,
                avoid_questions,
                timeout,
            )
            if replacement_q is None:
                return {
                    "success": False,
                    "message": "Invalid topic content returned by AI: unable to regenerate invalid quiz question.",
                }
            converted_quiz.append(replacement_q)
            seen_q_norms.add(normalize_question_text(replacement_q["question"]))
            avoid_questions.append(replacement_q["question"])

        converted_payload = {
            "title": parsed["title"].strip(),
            "content": parsed["content"].strip(),
            "notes": [x.strip() for x in notes_raw],
            "examples": [x.strip() for x in examples_raw],
            "quiz": converted_quiz,
        }
        final_err = validate_topic_content(converted_payload)
        if final_err is not None:
            return {
                "success": False,
                "message": f"Invalid topic content returned by AI: {final_err}",
            }

        return {
            "success": True,
            "data": converted_payload,
        }

    return {
        "success": False,
        "message": f"Invalid topic content returned by AI: {last_err or 'validation failed'}",
    }