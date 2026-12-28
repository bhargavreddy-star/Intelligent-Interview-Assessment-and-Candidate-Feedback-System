"""Adaptive assessment generation using 2-2-3-3 batches, index schemas, and truncation splitting."""

from __future__ import annotations

import json
import os
import time
from typing import Any

from services.ai_service import ask_gemini
from services.ai_validation import (
    ALLOWED_ASSESSMENT_CATEGORIES,
    get_assessment_schema,
    is_unrecoverable_ai_error,
    normalize_question_text,
    strip_markdown_fences,
    validate_and_convert_indexed_assessment_item,
    validate_assessment_questions,
)
from services.ollama_service import (
    PRIORITY_BACKGROUND,
    PRIORITY_INTERACTIVE,
    get_task_timeout,
    interactive_ollama_session,
)

TARGET_CATEGORY_COUNTS: dict[str, int] = {
    "Technical": 4,
    "Aptitude": 3,
    "Communication": 3,
}

# Adaptive batch plan: 2 Technical, 2 Technical, 3 Aptitude, 3 Communication = 10 total.
ADAPTIVE_BATCH_PLAN: tuple[tuple[str, int, str], ...] = (
    ("Technical", 2, "core fundamentals and practical usage"),
    ("Technical", 2, "architecture, debugging, performance, and security"),
    ("Aptitude", 3, "quantitative reasoning, logical deduction, and analytical word problems"),
    (
        "Communication",
        3,
        "professional email, active listening, teamwork, conflict resolution, and workplace etiquette",
    ),
)

MAX_SINGLE_ATTEMPTS_PER_SLOT = 3
MAX_TOTAL_ASSESSMENT_CALLS = 16

_COMMUNICATION_SCENARIOS = (
    "professional email",
    "active listening",
    "teamwork",
    "conflict resolution",
    "workplace etiquette",
)


def _get_float_env(name: str, default: float) -> float:
    raw = (os.getenv(name) or "").strip()
    if raw:
        try:
            return float(raw)
        except ValueError:
            pass
    return default


def _get_int_env(name: str, default: int) -> int:
    raw = (os.getenv(name) or "").strip()
    if raw:
        try:
            val = int(raw)
            if val > 0:
                return val
        except ValueError:
            pass
    return default


def get_assessment_generation_settings(count: int, *, concise_retry: bool = False) -> dict[str, Any]:
    """Return configurable generation options tuned for the requested question count."""
    num_ctx = _get_int_env("ASSESSMENT_NUM_CTX", 4096)
    temperature = _get_float_env("ASSESSMENT_TEMPERATURE", 0.1)
    top_p = _get_float_env("ASSESSMENT_TOP_P", 0.9)

    if count <= 1:
        num_predict = (
            _get_int_env("ASSESSMENT_NUM_PREDICT_1_RETRY", 450)
            if concise_retry
            else _get_int_env("ASSESSMENT_NUM_PREDICT_1", 350)
        )
    elif count == 2:
        num_predict = _get_int_env("ASSESSMENT_NUM_PREDICT_2", 650)
    else:
        num_predict = _get_int_env("ASSESSMENT_NUM_PREDICT_3", 900)

    return {
        "num_ctx": num_ctx,
        "temperature": temperature,
        "top_p": top_p,
        "num_predict": num_predict,
    }


def _concise_concept_hint(question_text: str) -> str:
    cleaned = " ".join(question_text.strip().split())
    return cleaned[:75].rstrip(" ?.")


def _category_guidance(category: str, focus_hint: str) -> str:
    if category == "Technical":
        return f"Test interview-level concepts from the role description ({focus_hint})."
    if category == "Aptitude":
        return f"Test moderate-difficulty {focus_hint}."
    return f"Test realistic workplace scenarios covering {focus_hint}."


def _build_batch_prompt(
    role: str,
    description: str,
    category: str,
    count: int,
    focus_hint: str,
    avoid_hints: list[str] | None = None,
) -> str:
    avoid_block = ""
    if avoid_hints:
        joined = "; ".join(avoid_hints)
        avoid_block = f"\nAvoid repeating concepts from: {joined}.\n"

    return (
        f"Generate {count} concise distinct {category} MCQs for {role} ({description}).\n"
        f"{_category_guidance(category, focus_hint)}{avoid_block}\n"
        "Return compact single-line JSON array ONLY (no indentation, no markdown, no explanations):\n"
        f'[{{"question":"...","options":["...","...","...","..."],"correctAnswerIndex":0,"category":"{category}"}}]\n'
        f"Rules: exactly {count} items; question <=22 words; each option <=10 words and distinct; "
        f'correctAnswerIndex integer 0..3 (varied); category "{category}".'
    )


def _build_single_prompt(
    role: str,
    description: str,
    category: str,
    avoid_hints: list[str],
    *,
    attempt: int = 1,
    concise_retry: bool = False,
) -> str:
    focus_hint = "a distinct concept"
    if category == "Communication":
        scenario = _COMMUNICATION_SCENARIOS[(len(avoid_hints) + attempt - 1) % len(_COMMUNICATION_SCENARIOS)]
        focus_hint = f"a scenario about {scenario}"

    avoid_block = ""
    if avoid_hints:
        joined = "; ".join(avoid_hints)
        avoid_block = f"\nDo NOT repeat concepts from: {joined}.\n"

    extra_concise = (
        " Keep question <=18 words and each option <=7 words."
        if concise_retry
        else " Keep question <=22 words and each option <=10 words."
    )

    return (
        f"Generate 1 concise {category} MCQ for {role} ({description}).\n"
        f"{_category_guidance(category, focus_hint)}{avoid_block}\n"
        "Return compact single-line JSON object ONLY (no indentation, no markdown, no explanations):\n"
        f'{{"question":"...","options":["...","...","...","..."],"correctAnswerIndex":1,"category":"{category}"}}\n'
        f'Rules: 4 distinct non-empty options; correctAnswerIndex integer 0..3; category "{category}".{extra_concise}'
    )


class _UnrecoverableAssessmentError(Exception):
    """Raised when Ollama is offline, missing, or unrecoverably misconfigured."""


def _record_diagnostic(
    state: dict[str, Any],
    *,
    category: str,
    requested_count: int,
    generated_count: int,
    valid_count: int,
    call_meta: dict[str, Any],
    duration_seconds: float,
    retry_reason: str | None,
) -> None:
    entry = {
        "category": category,
        "requested_count": requested_count,
        "generated_count": generated_count,
        "valid_count": valid_count,
        "prompt_tokens": call_meta.get("prompt_eval_count"),
        "eval_tokens": call_meta.get("eval_count"),
        "done_reason": call_meta.get("done_reason"),
        "retry_reason": retry_reason,
        "duration_seconds": round(duration_seconds, 2),
    }
    state["diagnostics"].append(entry)


def _invoke_model(
    state: dict[str, Any],
    prompt: str,
    *,
    count: int,
    concise_retry: bool = False,
    priority: int = PRIORITY_INTERACTIVE,
) -> tuple[str, dict[str, Any], float]:
    if state["calls_used"] >= MAX_TOTAL_ASSESSMENT_CALLS:
        raise RuntimeError("Exceeded maximum assessment generation attempts.")

    remaining_budget = state["deadline"] - time.monotonic()
    if remaining_budget <= 1.0:
        raise TimeoutError("Assessment generation exceeded total time budget.")

    settings = get_assessment_generation_settings(count, concise_retry=concise_retry)
    state["calls_used"] += 1
    call_meta: dict[str, Any] = {}
    t0 = time.perf_counter()
    raw = ask_gemini(
        prompt,
        temperature=settings["temperature"],
        max_tokens=settings["num_predict"],
        num_ctx=settings["num_ctx"],
        top_p=settings["top_p"],
        response_format=get_assessment_schema(count),
        timeout=min(remaining_budget, 180.0 if count > 1 else 120.0),
        metadata_out=call_meta,
        priority=priority,
    )
    elapsed = time.perf_counter() - t0
    state["last_raw"] = raw or state["last_raw"]
    return raw, call_meta, elapsed


def _accept_items(
    state: dict[str, Any],
    items: list[Any],
    *,
    category: str,
) -> tuple[int, list[str]]:
    added = 0
    errors: list[str] = []
    for idx, item in enumerate(items, start=1):
        if state["accepted_counts"][category] >= TARGET_CATEGORY_COUNTS[category]:
            break
        converted, err = validate_and_convert_indexed_assessment_item(
            item,
            idx=idx,
            expected_category=category,
            existing_questions=state["accepted_norm_set"],
        )
        if err is not None or converted is None:
            errors.append(err or "invalid item")
            if isinstance(item, dict) and isinstance(item.get("question"), str):
                hint = _concise_concept_hint(item["question"])
                if hint and hint not in state["rejected_by_category"][category]:
                    state["rejected_by_category"][category].append(hint)
            continue

        state["accepted"].append(converted)
        state["accepted_norm_set"].add(normalize_question_text(converted["question"]))
        state["accepted_counts"][category] += 1
        added += 1
    return added, errors


def _generate_single_question(
    role: str,
    description: str,
    category: str,
    state: dict[str, Any],
    *,
    initial_retry_reason: str | None = None,
) -> bool:
    """Generate one valid unique question for `category`, allowing 1 truncation retry."""
    concise_retry = False
    truncated_retried = False
    last_reason = initial_retry_reason

    for attempt in range(1, MAX_SINGLE_ATTEMPTS_PER_SLOT + 1):
        if state["calls_used"] >= MAX_TOTAL_ASSESSMENT_CALLS:
            return False
        if state["deadline"] - time.monotonic() <= 1.0:
            return False

        avoid_hints = [
            _concise_concept_hint(q["question"])
            for q in state["accepted"]
            if q["category"] == category
        ] + state["rejected_by_category"][category][-4:]

        prompt = _build_single_prompt(
            role,
            description,
            category,
            avoid_hints,
            attempt=attempt,
            concise_retry=concise_retry,
        )
        raw, call_meta, elapsed = _invoke_model(
            state,
            prompt,
            count=1,
            concise_retry=concise_retry,
        )
        done_reason = call_meta.get("done_reason")

        if raw.startswith("AI Error"):
            if is_unrecoverable_ai_error(raw):
                raise _UnrecoverableAssessmentError(raw)
            last_reason = raw
            _record_diagnostic(
                state,
                category=category,
                requested_count=1,
                generated_count=0,
                valid_count=0,
                call_meta=call_meta,
                duration_seconds=elapsed,
                retry_reason=last_reason,
            )
            continue

        if done_reason == "length":
            last_reason = "truncated_length"
            _record_diagnostic(
                state,
                category=category,
                requested_count=1,
                generated_count=0,
                valid_count=0,
                call_meta=call_meta,
                duration_seconds=elapsed,
                retry_reason=last_reason,
            )
            print(
                f"[Assessment] Single {category} response truncated (done_reason=length, "
                f"eval_tokens={call_meta.get('eval_count')}); "
                f"{'retrying concisely' if not truncated_retried else 'truncation retry exhausted'}."
            )
            if not truncated_retried:
                concise_retry = True
                truncated_retried = True
                continue
            return False

        try:
            candidate = json.loads(strip_markdown_fences(raw))
        except Exception as exc:
            last_reason = f"invalid_json: {exc}"
            _record_diagnostic(
                state,
                category=category,
                requested_count=1,
                generated_count=0,
                valid_count=0,
                call_meta=call_meta,
                duration_seconds=elapsed,
                retry_reason=last_reason,
            )
            continue

        added, errs = _accept_items(state, [candidate], category=category)
        _record_diagnostic(
            state,
            category=category,
            requested_count=1,
            generated_count=1,
            valid_count=added,
            call_meta=call_meta,
            duration_seconds=elapsed,
            retry_reason=errs[0] if errs else last_reason,
        )
        if added == 1:
            return True
        last_reason = errs[0] if errs else "validation_failed"

    return False


def _generate_category_batch(
    role: str,
    description: str,
    category: str,
    count: int,
    focus_hint: str,
    state: dict[str, Any],
) -> None:
    """Generate `count` questions for `category`, splitting immediately on truncation."""
    if count <= 0:
        return
    if count == 1:
        if not _generate_single_question(role, description, category, state):
            raise RuntimeError(f"Unable to generate valid unique {category} question.")
        return

    avoid_hints = [
        _concise_concept_hint(q["question"])
        for q in state["accepted"]
        if q["category"] == category
    ] + state["rejected_by_category"][category][-4:]

    prompt = _build_batch_prompt(
        role,
        description,
        category,
        count,
        focus_hint,
        avoid_hints=avoid_hints,
    )
    raw, call_meta, elapsed = _invoke_model(state, prompt, count=count)
    done_reason = call_meta.get("done_reason")

    if raw.startswith("AI Error"):
        if is_unrecoverable_ai_error(raw):
            raise _UnrecoverableAssessmentError(raw)
        _record_diagnostic(
            state,
            category=category,
            requested_count=count,
            generated_count=0,
            valid_count=0,
            call_meta=call_meta,
            duration_seconds=elapsed,
            retry_reason=raw,
        )
        print(f"[Assessment Split] {category} batch of {count} failed ({raw}); splitting smaller.")
        _split_batch(role, description, category, count, focus_hint, state)
        return

    if done_reason == "length":
        _record_diagnostic(
            state,
            category=category,
            requested_count=count,
            generated_count=0,
            valid_count=0,
            call_meta=call_meta,
            duration_seconds=elapsed,
            retry_reason="truncated_length",
        )
        print(
            f"[Assessment Split] {category} batch of {count} truncated (done_reason=length, "
            f"eval_tokens={call_meta.get('eval_count')}); splitting into smaller requests."
        )
        _split_batch(role, description, category, count, focus_hint, state)
        return

    try:
        parsed = json.loads(strip_markdown_fences(raw))
    except Exception as exc:
        _record_diagnostic(
            state,
            category=category,
            requested_count=count,
            generated_count=0,
            valid_count=0,
            call_meta=call_meta,
            duration_seconds=elapsed,
            retry_reason=f"invalid_json: {exc}",
        )
        print(f"[Assessment Split] {category} batch of {count} invalid JSON ({exc}); splitting smaller.")
        _split_batch(role, description, category, count, focus_hint, state)
        return

    if not isinstance(parsed, list):
        _record_diagnostic(
            state,
            category=category,
            requested_count=count,
            generated_count=0,
            valid_count=0,
            call_meta=call_meta,
            duration_seconds=elapsed,
            retry_reason=f"expected_list_got_{type(parsed).__name__}",
        )
        _split_batch(role, description, category, count, focus_hint, state)
        return

    added, errs = _accept_items(state, parsed, category=category)
    _record_diagnostic(
        state,
        category=category,
        requested_count=count,
        generated_count=len(parsed),
        valid_count=added,
        call_meta=call_meta,
        duration_seconds=elapsed,
        retry_reason="; ".join(errs) if errs else None,
    )

    missing = count - added
    for _ in range(missing):
        if not _generate_single_question(
            role,
            description,
            category,
            state,
            initial_retry_reason="replace_invalid_or_duplicate",
        ):
            raise RuntimeError(f"Unable to replace invalid/duplicate {category} question.")


def _split_batch(
    role: str,
    description: str,
    category: str,
    count: int,
    focus_hint: str,
    state: dict[str, Any],
) -> None:
    """Split a failed/truncated 3-question batch into 2+1, or 2-question batch into 1+1."""
    if count >= 3:
        _generate_category_batch(role, description, category, 2, focus_hint, state)
        _generate_category_batch(role, description, category, count - 2, focus_hint, state)
        return

    for _ in range(count):
        if not _generate_single_question(
            role,
            description,
            category,
            state,
            initial_retry_reason="split_from_2",
        ):
            raise RuntimeError(f"Unable to generate {category} question after splitting.")


def generate_question_bank_batch_with_ai(
    role: str,
    description: str,
    category: str,
    *,
    count: int = 2,
    existing_norms: set[str] | None = None,
    avoid_hints: list[str] | None = None,
    priority: int = PRIORITY_BACKGROUND,
) -> tuple[list[dict[str, Any]], str | None]:
    """Generate a small validated indexed MCQ batch for background question bank replenishment."""
    if category not in ALLOWED_ASSESSMENT_CATEGORIES:
        return [], f"Invalid category {category!r}"

    batch_count = max(1, min(count, 3))
    settings = get_assessment_generation_settings(batch_count)
    prompt = _build_batch_prompt(
        role,
        description or role,
        category,
        batch_count,
        "core practical concepts and real-world scenarios",
        avoid_hints=avoid_hints or [],
    )
    call_meta: dict[str, Any] = {}
    raw = ask_gemini(
        prompt,
        temperature=settings["temperature"],
        max_tokens=settings["num_predict"],
        num_ctx=settings["num_ctx"],
        top_p=settings["top_p"],
        response_format=get_assessment_schema(batch_count),
        timeout=min(get_task_timeout("assessment_generate"), 180.0),
        metadata_out=call_meta,
        priority=priority,
    )

    if not raw or raw.startswith("AI Error"):
        return [], raw or "AI did not return a response"
    if call_meta.get("done_reason") == "length":
        return [], "truncated_length"

    try:
        parsed = json.loads(strip_markdown_fences(raw))
    except Exception as exc:
        return [], f"Invalid JSON: {exc}"

    candidates = [parsed] if (batch_count == 1 and isinstance(parsed, dict)) else parsed
    if not isinstance(candidates, list):
        return [], "Expected JSON list of questions"

    seen_norms = set(existing_norms or set())
    accepted_raw: list[dict[str, Any]] = []
    for idx, item in enumerate(candidates, start=1):
        converted, err = validate_and_convert_indexed_assessment_item(
            item,
            idx=idx,
            expected_category=category,
            existing_questions=seen_norms,
        )
        if err is not None or converted is None:
            continue
        seen_norms.add(normalize_question_text(converted["question"]))
        accepted_raw.append(
            {
                "question": converted["question"],
                "options": converted["options"],
                "correctAnswerIndex": int(item["correctAnswerIndex"]),
                "category": converted["category"],
            }
        )

    if not accepted_raw:
        return [], "No valid unique questions generated in batch"
    return accepted_raw, None


def generate_assessment_questions_with_ai(
    data,
    *,
    diagnostics_out: list[dict[str, Any]] | None = None,
):
    """Run live adaptive 2-2-3-3 Mistral assessment generation (used for AI generation & maintenance)."""
    role = data.role.strip()
    description = data.description.strip()

    if not role:
        return {
            "success": False,
            "message": "Role is required",
        }

    total_t0 = time.perf_counter()
    total_timeout = get_task_timeout("assessment_generate")

    state: dict[str, Any] = {
        "accepted": [],
        "accepted_norm_set": set(),
        "accepted_counts": {cat: 0 for cat in ALLOWED_ASSESSMENT_CATEGORIES},
        "rejected_by_category": {cat: [] for cat in ALLOWED_ASSESSMENT_CATEGORIES},
        "calls_used": 0,
        "deadline": time.monotonic() + total_timeout,
        "diagnostics": [],
        "last_raw": "",
    }

    try:
        with interactive_ollama_session():
            for category, count, focus_hint in ADAPTIVE_BATCH_PLAN:
                _generate_category_batch(role, description, category, count, focus_hint, state)
    except _UnrecoverableAssessmentError as exc:
        if diagnostics_out is not None:
            diagnostics_out.extend(state["diagnostics"])
        return {
            "success": False,
            "message": str(exc),
        }
    except (RuntimeError, TimeoutError) as exc:
        if diagnostics_out is not None:
            diagnostics_out.extend(state["diagnostics"])
        return {
            "success": False,
            "message": f"Invalid assessment generated by AI: {exc}",
            "raw_response": state["last_raw"],
        }

    if diagnostics_out is not None:
        diagnostics_out.extend(state["diagnostics"])

    accepted = state["accepted"]
    final_err = validate_assessment_questions(accepted)
    if final_err is not None:
        return {
            "success": False,
            "message": f"Invalid assessment generated by AI: {final_err}",
            "raw_response": state["last_raw"],
        }

    total_dt = time.perf_counter() - total_t0
    print(
        f"[Assessment AI] Validated 10 unique questions in {total_dt:.2f}s "
        f"(calls={state['calls_used']}, distribution={state['accepted_counts']})"
    )
    return {
        "success": True,
        "questions": accepted,
    }


def generate_assessment_questions(
    data,
    *,
    user_email: str | None = None,
    diagnostics_out: list[dict[str, Any]] | None = None,
):
    """Serve instant 10-question assessment from MongoDB question bank with curated fallback."""
    from services.question_bank_service import select_assessment_questions

    role = (getattr(data, "role", "") or "").strip()
    description = (getattr(data, "description", "") or "").strip()
    student_email = (user_email or getattr(data, "user_email", None) or "").strip().lower() or None

    return select_assessment_questions(
        role,
        description,
        user_email=student_email,
    )
