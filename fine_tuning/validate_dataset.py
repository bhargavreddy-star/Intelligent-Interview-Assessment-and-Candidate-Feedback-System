"""Dataset validator for the AI Interview Assistant Mistral fine-tuning pipeline.

Validates train.jsonl and val.jsonl against the exact prompt/response contracts
used by the existing FastAPI backend services.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_EVAL_KEYS = {
    "overall",
    "technical",
    "communication",
    "confidence",
    "problem_solving",
    "feedback",
    "strengths",
    "weaknesses",
    "recommendation",
    "next_steps",
}

ALLOWED_ASSESSMENT_CATEGORIES = {"Technical", "Aptitude", "Communication"}

REQUIRED_TASKS = {
    "interview_eval",
    "interview_start",
    "interview_next",
    "assessment_generate",
    "course_generate",
    "topic_content",
    "topic_weak_areas",
}


def _word_count(text: str) -> int:
    return len(text.split())


def _has_markdown_fence(text: str) -> bool:
    stripped = text.strip()
    return stripped.startswith("```") or stripped.endswith("```")


def validate_interview_eval(assistant_text: str) -> list[str]:
    errors: list[str] = []
    if _has_markdown_fence(assistant_text):
        errors.append("interview_eval output must not be wrapped in markdown fences")

    try:
        data = json.loads(assistant_text)
    except json.JSONDecodeError as exc:
        return [f"interview_eval invalid JSON: {exc}"]

    if not isinstance(data, dict):
        return ["interview_eval output must be a JSON object"]

    missing = REQUIRED_EVAL_KEYS - set(data.keys())
    if missing:
        errors.append(f"interview_eval missing keys: {sorted(missing)}")
        return errors

    overall = data["overall"]
    if not isinstance(overall, (int, float)) or not (0 <= overall <= 10):
        errors.append(f"overall must be 0..10, got {overall!r}")

    for key in ("technical", "communication", "confidence", "problem_solving"):
        val = data[key]
        if not isinstance(val, (int, float)) or not (0 <= val <= 100):
            errors.append(f"{key} must be 0..100, got {val!r}")

    for key in ("feedback", "recommendation"):
        if not isinstance(data[key], str) or not data[key].strip():
            errors.append(f"{key} must be a non-empty string")

    for key in ("strengths", "weaknesses", "next_steps"):
        arr = data[key]
        if not isinstance(arr, list) or len(arr) != 3 or not all(isinstance(x, str) and x.strip() for x in arr):
            errors.append(f"{key} must be a list of exactly 3 non-empty strings")

    return errors


def validate_interview_question(task: str, user_text: str, assistant_text: str) -> list[str]:
    errors: list[str] = []
    text = assistant_text.strip()
    if not text:
        return [f"{task} output is empty"]

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) > 2:
        errors.append(f"{task} output exceeds 2 lines ({len(lines)} lines)")

    if re.match(r"^(Q?\d+[\).:\-]|[-*])\s+", text, flags=re.IGNORECASE):
        errors.append(f"{task} output must not include numbering or bullets")

    if task == "interview_next" and "Already Asked:" in user_text:
        after_header = user_text.split("Already Asked:", 1)[1].split("Rules:", 1)[0]
        asked = {line.strip().lower() for line in after_header.splitlines() if line.strip()}
        if text.lower() in asked:
            errors.append("interview_next repeated a question from Already Asked")

    return errors


def validate_assessment_generate(assistant_text: str) -> list[str]:
    errors: list[str] = []
    if _has_markdown_fence(assistant_text):
        errors.append("assessment_generate output must not contain markdown fences")

    try:
        items = json.loads(assistant_text)
    except json.JSONDecodeError as exc:
        return [f"assessment_generate invalid JSON: {exc}"]

    if not isinstance(items, list) or len(items) != 10:
        return [f"assessment_generate must be a JSON array of 10 questions, got {type(items).__name__} len={len(items) if isinstance(items, list) else 'n/a'}"]

    cat_counts = {c: 0 for c in ALLOWED_ASSESSMENT_CATEGORIES}
    for idx, q in enumerate(items, start=1):
        if not isinstance(q, dict):
            errors.append(f"Question {idx} is not an object")
            continue
        for k in ("question", "options", "answer", "category"):
            if k not in q:
                errors.append(f"Question {idx} missing {k}")
        opts = q.get("options")
        if not isinstance(opts, list) or len(opts) != 4 or not all(isinstance(o, str) and o.strip() for o in opts):
            errors.append(f"Question {idx} options must be 4 non-empty strings")
        elif q.get("answer") not in opts:
            errors.append(f"Question {idx} answer must match one of options")

        cat = q.get("category")
        if cat not in ALLOWED_ASSESSMENT_CATEGORIES:
            errors.append(f"Question {idx} invalid category {cat!r}")
        else:
            cat_counts[cat] += 1

    expected = {"Technical": 4, "Aptitude": 3, "Communication": 3}
    if cat_counts != expected:
        errors.append(f"Category counts {cat_counts} do not match {expected}")

    return errors


def _collect_mcq_positions(task: str, assistant_text: str, pos_counts: dict[int, int]) -> None:
    try:
        parsed = json.loads(assistant_text)
    except json.JSONDecodeError:
        return

    if task == "assessment_generate" and isinstance(parsed, list):
        for q in parsed:
            opts = q.get("options") if isinstance(q, dict) else None
            ans = q.get("answer") if isinstance(q, dict) else None
            if isinstance(opts, list) and ans in opts:
                idx = opts.index(ans)
                if 0 <= idx <= 3:
                    pos_counts[idx] += 1
    elif task == "course_generate" and isinstance(parsed, list):
        for mod in parsed:
            for topic in (mod.get("topics", []) if isinstance(mod, dict) else []):
                for q in (topic.get("quiz", []) if isinstance(topic, dict) else []):
                    ca = q.get("correctAnswer") if isinstance(q, dict) else None
                    if isinstance(ca, int) and 0 <= ca <= 3:
                        pos_counts[ca] += 1
    elif task == "topic_content" and isinstance(parsed, dict):
        for q in parsed.get("quiz", []):
            opts = q.get("options") if isinstance(q, dict) else None
            ans = q.get("correctAnswer") if isinstance(q, dict) else None
            if isinstance(opts, list) and ans in opts:
                idx = opts.index(ans)
                if 0 <= idx <= 3:
                    pos_counts[idx] += 1


def validate_course_generate(assistant_text: str) -> list[str]:
    errors: list[str] = []
    if _has_markdown_fence(assistant_text):
        errors.append("course_generate output must not contain markdown fences")
    if len(assistant_text) >= 15000:
        errors.append(f"course_generate length {len(assistant_text)} exceeds 15000 chars")

    try:
        modules = json.loads(assistant_text)
    except json.JSONDecodeError as exc:
        return [f"course_generate invalid JSON: {exc}"]

    if not isinstance(modules, list) or len(modules) != 3:
        return ["course_generate must contain exactly 3 modules"]

    for m_idx, mod in enumerate(modules, start=1):
        if not isinstance(mod, dict):
            errors.append(f"Module {m_idx} is not an object")
            continue
        for k in ("id", "title", "description", "topics"):
            if k not in mod:
                errors.append(f"Module {m_idx} missing {k}")
        if isinstance(mod.get("description"), str) and _word_count(mod["description"]) > 25:
            errors.append(f"Module {m_idx} description exceeds 25 words")

        topics = mod.get("topics")
        if not isinstance(topics, list) or len(topics) != 3:
            errors.append(f"Module {m_idx} must contain exactly 3 topics")
            continue
        for t_idx, topic in enumerate(topics, start=1):
            if not isinstance(topic, dict):
                errors.append(f"Module {m_idx} topic {t_idx} is not an object")
                continue
            for k in ("id", "title", "description", "content", "examples", "notes", "quiz"):
                if k not in topic:
                    errors.append(f"Module {m_idx} topic {t_idx} missing {k}")
            if isinstance(topic.get("description"), str) and _word_count(topic["description"]) > 15:
                errors.append(f"Module {m_idx} topic {t_idx} description exceeds 15 words")

            content = topic.get("content", "")
            if not isinstance(content, str) or not content.strip():
                errors.append(f"Module {m_idx} topic {t_idx} content must be a non-empty string")
            else:
                wc = _word_count(content)
                if not (150 <= wc <= 200):
                    errors.append(
                        f"Module {m_idx} topic {t_idx} content word count {wc} outside 150..200"
                    )

            examples = topic.get("examples", [])
            if not isinstance(examples, list) or len(examples) != 2 or not all(isinstance(x, str) and x.strip() for x in examples):
                errors.append(f"Module {m_idx} topic {t_idx} must have 2 non-empty examples")

            notes = topic.get("notes", [])
            if not isinstance(notes, list) or len(notes) != 3 or not all(isinstance(x, str) and x.strip() for x in notes):
                errors.append(f"Module {m_idx} topic {t_idx} must have 3 non-empty notes")

            quiz = topic.get("quiz", [])
            if not isinstance(quiz, list) or len(quiz) != 3:
                errors.append(f"Module {m_idx} topic {t_idx} must have 3 quiz questions")
                continue
            for q_idx, q in enumerate(quiz, start=1):
                if not isinstance(q, dict):
                    errors.append(f"M{m_idx}T{t_idx}Q{q_idx} is not an object")
                    continue
                opts = q.get("options", [])
                if not isinstance(opts, list) or len(opts) != 4 or not all(isinstance(o, str) and o.strip() for o in opts):
                    errors.append(f"M{m_idx}T{t_idx}Q{q_idx} must have 4 non-empty options")
                ca = q.get("correctAnswer")
                if isinstance(ca, bool) or not isinstance(ca, int) or not (0 <= ca <= 3):
                    errors.append(f"M{m_idx}T{t_idx}Q{q_idx} correctAnswer must be int 0..3")

    return errors


def validate_topic_content(assistant_text: str) -> list[str]:
    errors: list[str] = []
    if _has_markdown_fence(assistant_text):
        errors.append("topic_content output must not contain markdown fences")
    try:
        data = json.loads(assistant_text)
    except json.JSONDecodeError as exc:
        return [f"topic_content invalid JSON: {exc}"]
    if not isinstance(data, dict):
        return ["topic_content must be a JSON object"]
    for k in ("title", "content", "notes", "examples", "quiz"):
        if k not in data:
            errors.append(f"topic_content missing {k}")
    if not isinstance(data.get("title"), str) or not data["title"].strip():
        errors.append("topic_content title must be a non-empty string")
    if not isinstance(data.get("content"), str) or not data["content"].strip():
        errors.append("topic_content content must be a non-empty string")
    for list_key in ("notes", "examples"):
        val = data.get(list_key)
        if not isinstance(val, list) or not val or not all(isinstance(x, str) and x.strip() for x in val):
            errors.append(f"topic_content {list_key} must be a non-empty list of strings")
    quiz = data.get("quiz")
    if not isinstance(quiz, list) or not quiz:
        errors.append("topic_content quiz must be a non-empty list")
    else:
        for idx, q in enumerate(quiz, start=1):
            if not isinstance(q, dict):
                errors.append(f"topic_content quiz {idx} is not an object")
                continue
            opts = q.get("options")
            ans = q.get("correctAnswer")
            if not isinstance(opts, list) or len(opts) != 4 or not all(isinstance(o, str) and o.strip() for o in opts):
                errors.append(f"topic_content quiz {idx} options must be 4 non-empty strings")
            elif not isinstance(ans, str) or ans not in opts:
                errors.append(f"topic_content quiz {idx} correctAnswer must match one of options")
    return errors


def validate_topic_weak_areas(assistant_text: str) -> list[str]:
    errors: list[str] = []
    lines = [line.strip() for line in assistant_text.splitlines() if line.strip()]
    if not (1 <= len(lines) <= 5):
        errors.append(f"topic_weak_areas must have 1..5 lines, got {len(lines)}")
    for line in lines:
        if re.match(r"^(\d+[\).:\-]|[-*])\s+", line):
            errors.append(f"topic_weak_areas line must not have numbering/bullets: {line!r}")
    return errors


def validate_file(path: Path) -> tuple[int, dict[str, int], int, dict[int, int], list[str], list[str]]:
    if not path.exists():
        return 0, {}, 0, {0: 0, 1: 0, 2: 0, 3: 0}, [f"File not found: {path}"], []

    total = 0
    task_counts: dict[str, int] = {}
    review_needed = 0
    mcq_positions: dict[int, int] = {0: 0, 1: 0, 2: 0, 3: 0}
    errors: list[str] = []
    warnings: list[str] = []

    with path.open("r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            raw = raw.strip()
            if not raw:
                continue
            total += 1
            try:
                record: dict[str, Any] = json.loads(raw)
            except json.JSONDecodeError as exc:
                errors.append(f"{path.name}:{line_no}: invalid JSONL line: {exc}")
                continue

            meta = record.get("metadata", {})
            task = meta.get("task", "unknown")
            task_counts[task] = task_counts.get(task, 0) + 1
            if meta.get("review_status") == "SYNTHETIC_NEEDS_HUMAN_REVIEW":
                review_needed += 1

            messages = record.get("messages")
            if (
                not isinstance(messages, list)
                or len(messages) != 2
                or messages[0].get("role") != "user"
                or messages[1].get("role") != "assistant"
            ):
                errors.append(f"{path.name}:{line_no}: messages must be [user, assistant]")
                continue

            user_text = messages[0].get("content", "")
            assistant_text = messages[1].get("content", "")

            if task == "interview_eval":
                task_errs = validate_interview_eval(assistant_text)
            elif task in ("interview_start", "interview_next"):
                task_errs = validate_interview_question(task, user_text, assistant_text)
            elif task == "assessment_generate":
                task_errs = validate_assessment_generate(assistant_text)
                _collect_mcq_positions(task, assistant_text, mcq_positions)
            elif task == "course_generate":
                task_errs = validate_course_generate(assistant_text)
                _collect_mcq_positions(task, assistant_text, mcq_positions)
            elif task == "topic_content":
                task_errs = validate_topic_content(assistant_text)
                _collect_mcq_positions(task, assistant_text, mcq_positions)
            elif task == "topic_weak_areas":
                task_errs = validate_topic_weak_areas(assistant_text)
            else:
                task_errs = [f"Unknown metadata.task {task!r}"]

            for err in task_errs:
                errors.append(f"{path.name}:{line_no}: {err}")

    missing_tasks = sorted(REQUIRED_TASKS - set(task_counts.keys()))
    if missing_tasks:
        errors.append(f"{path.name}: missing coverage for required tasks: {missing_tasks}")

    total_mcqs = sum(mcq_positions.values())
    if total_mcqs >= 8:
        for pos, count in mcq_positions.items():
            share = count / total_mcqs
            if count == 0 or share > 0.45:
                warnings.append(
                    f"{path.name}: MCQ answer position bias detected (counts={mcq_positions}, pos {pos}={count}/{total_mcqs})"
                )

    return total, task_counts, review_needed, mcq_positions, errors, warnings


def main() -> int:
    base = Path(__file__).resolve().parent / "dataset"
    files = [base / "train.jsonl", base / "val.jsonl"]
    all_errors: list[str] = []
    all_warnings: list[str] = []

    for fp in files:
        total, counts, review_needed, mcq_pos, errs, warns = validate_file(fp)
        print(
            f"[{fp.name}] records={total}, tasks={counts}, "
            f"mcq_positions={mcq_pos}, synthetic_needs_review={review_needed}"
        )
        all_errors.extend(errs)
        all_warnings.extend(warns)

    if all_warnings:
        print("\nWARNINGS:")
        for warn in all_warnings:
            print(f"  - {warn}")

    if all_errors:
        print("\nVALIDATION FAILED:")
        for err in all_errors:
            print(f"  - {err}")
        return 1

    print("\nVALIDATION PASSED: All JSONL records match project schemas and cover all 7 tasks.")
    print("NOTE: Examples labeled SYNTHETIC_NEEDS_HUMAN_REVIEW are starter templates and should be reviewed/expanded before production training.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
