"""Task-specific Ollama JSON schemas, Python validators, and single-retry helpers."""

from __future__ import annotations

import json
import math
import re
from typing import Any, Callable

ALLOWED_ASSESSMENT_CATEGORIES = ("Technical", "Aptitude", "Communication")

INTERVIEW_QUESTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["question"],
    "properties": {
        "question": {"type": "string"},
    },
}

INTERVIEW_EVAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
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
    ],
    "properties": {
        "overall": {
            "type": "integer",
            "minimum": 0,
            "maximum": 10,
            "enum": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        },
        "technical": {"type": "integer", "minimum": 0, "maximum": 100},
        "communication": {"type": "integer", "minimum": 0, "maximum": 100},
        "confidence": {"type": "integer", "minimum": 0, "maximum": 100},
        "problem_solving": {"type": "integer", "minimum": 0, "maximum": 100},
        "feedback": {"type": "string"},
        "strengths": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 3,
            "maxItems": 3,
        },
        "weaknesses": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 3,
            "maxItems": 3,
        },
        "recommendation": {"type": "string"},
        "next_steps": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 3,
            "maxItems": 3,
        },
    },
}

_ASSESSMENT_ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["question", "options", "correctAnswerIndex", "category"],
    "properties": {
        "question": {"type": "string"},
        "options": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 4,
            "maxItems": 4,
        },
        "correctAnswerIndex": {
            "type": "integer",
            "minimum": 0,
            "maximum": 3,
            "enum": [0, 1, 2, 3],
        },
        "category": {
            "type": "string",
            "enum": list(ALLOWED_ASSESSMENT_CATEGORIES),
        },
    },
}

def get_assessment_schema(count: int) -> dict[str, Any]:
    """Return a strict JSON schema matching the exact requested question count."""
    if count == 1:
        return ASSESSMENT_SINGLE_SCHEMA
    return {
        "type": "array",
        "minItems": count,
        "maxItems": count,
        "items": _ASSESSMENT_ITEM_SCHEMA,
    }


ASSESSMENT_GENERATE_SCHEMA: dict[str, Any] = get_assessment_schema(10)
ASSESSMENT_BATCH_SCHEMA: dict[str, Any] = get_assessment_schema(5)
ASSESSMENT_BATCH_3_SCHEMA: dict[str, Any] = get_assessment_schema(3)
ASSESSMENT_BATCH_2_SCHEMA: dict[str, Any] = get_assessment_schema(2)
ASSESSMENT_SINGLE_SCHEMA: dict[str, Any] = _ASSESSMENT_ITEM_SCHEMA

_COURSE_MODULE_ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["id", "title", "description", "topics"],
    "properties": {
        "id": {"type": "integer"},
        "title": {"type": "string"},
        "description": {"type": "string"},
        "topics": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "id",
                    "title",
                    "description",
                    "content",
                    "examples",
                    "notes",
                    "quiz",
                ],
                "properties": {
                    "id": {"type": "integer"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "content": {"type": "string"},
                    "examples": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 2,
                        "maxItems": 2,
                    },
                    "notes": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 3,
                        "maxItems": 3,
                    },
                    "quiz": {
                        "type": "array",
                        "minItems": 3,
                        "maxItems": 3,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["question", "options", "correctAnswer"],
                            "properties": {
                                "question": {"type": "string"},
                                "options": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "minItems": 4,
                                    "maxItems": 4,
                                },
                                "correctAnswer": {
                                    "type": "integer",
                                    "minimum": 0,
                                    "maximum": 3,
                                    "enum": [0, 1, 2, 3],
                                },
                            },
                        },
                    },
                },
            },
        },
    },
}

COURSE_GENERATE_SCHEMA: dict[str, Any] = {
    "type": "array",
    "minItems": 3,
    "maxItems": 3,
    "items": _COURSE_MODULE_ITEM_SCHEMA,
}

COURSE_MODULE_SCHEMA: dict[str, Any] = _COURSE_MODULE_ITEM_SCHEMA

TOPIC_WEAK_AREAS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["weak_areas"],
    "properties": {
        "weak_areas": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1,
            "maxItems": 5,
        }
    },
}

TOPIC_QUIZ_ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["question", "options", "correctAnswerIndex"],
    "properties": {
        "question": {"type": "string"},
        "options": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 4,
            "maxItems": 4,
        },
        "correctAnswerIndex": {
            "type": "integer",
            "minimum": 0,
            "maximum": 3,
            "enum": [0, 1, 2, 3],
        },
    },
}

TOPIC_CONTENT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "content", "notes", "examples", "quiz"],
    "properties": {
        "title": {"type": "string"},
        "content": {"type": "string"},
        "notes": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1,
        },
        "examples": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1,
        },
        "quiz": {
            "type": "array",
            "minItems": 1,
            "items": TOPIC_QUIZ_ITEM_SCHEMA,
        },
    },
}


def strip_markdown_fences(text: str) -> str:
    """Remove optional leading/trailing markdown code fences around JSON."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```json\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"^```", "", cleaned)
    cleaned = re.sub(r"```$", "", cleaned)
    return cleaned.strip()


def _is_valid_number(value: Any, min_val: float, max_val: float) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and min_val <= value <= max_val
    )


def _is_valid_int(value: Any, min_val: int, max_val: int | None = None) -> bool:
    if isinstance(value, bool) or not isinstance(value, int):
        return False
    if value < min_val:
        return False
    if max_val is not None and value > max_val:
        return False
    return True


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_non_empty_str_list(
    value: Any,
    *,
    exact_len: int | None = None,
    min_len: int | None = None,
) -> bool:
    if not isinstance(value, list):
        return False
    if exact_len is not None and len(value) != exact_len:
        return False
    if min_len is not None and len(value) < min_len:
        return False
    return all(_is_non_empty_str(item) for item in value)


def validate_interview_eval(data: Any) -> str | None:
    """Validate interview answer evaluation fields, score bounds, and array lengths."""
    if not isinstance(data, dict):
        return "Evaluation must be a JSON object."

    required_keys = (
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
    )
    missing = [key for key in required_keys if key not in data]
    if missing:
        return f"Missing required evaluation fields: {', '.join(missing)}."

    if not _is_valid_number(data["overall"], 0, 10):
        return f"Field 'overall' must be between 0 and 10, got {data['overall']!r}."

    for field in ("technical", "communication", "confidence", "problem_solving"):
        if not _is_valid_number(data[field], 0, 100):
            return f"Field '{field}' must be between 0 and 100, got {data[field]!r}."

    for field in ("feedback", "recommendation"):
        if not _is_non_empty_str(data[field]):
            return f"Field '{field}' must be a non-empty string."

    for field in ("strengths", "weaknesses", "next_steps"):
        if not _is_non_empty_str_list(data[field], exact_len=3):
            return f"Field '{field}' must be an array of exactly 3 non-empty strings."

    return None


_INTERVIEW_CONTAMINATION_RE = re.compile(
    r"(?i)("
    r"rules\s*:|already\s+asked\s*:|candidate\s+role\s*:|difficulty\s*:|"
    r"return\s+only\s+valid\s+json|return\s+json\s+only|evaluate\s+only\s+the\s+current|"
    r"all\s+remaining\s+scores|no\s+numbering|no\s+explanation|maximum\s+two\s+lines|"
    r"generate\s+one\s+interview\s+question|weak\s+areas?\s*:|weak_areas|"
    r'"overall"\s*:|"technical"\s*:|"communication"\s*:|"confidence"\s*:|'
    r'"problem_solving"\s*:|"feedback"\s*:|"strengths"\s*:|"weaknesses"\s*:|'
    r'"recommendation"\s*:|"next_steps"\s*:|'
    r"(?:^|\n)\s*(?:weak\s+areas?|strengths?|weaknesses?|next\s+steps?|feedback|recommendation|overall)\s*[:\-]"
    r")"
)


def validate_interview_question_text(
    text: Any,
    *,
    existing_questions: set[str] | None = None,
) -> str | None:
    """Validate that an interview question is a single clean, complete, non-duplicate question."""
    if not isinstance(text, str) or not text.strip():
        return "Interview question must be a non-empty string."

    q = text.strip()
    if len(q) < 12 or len(q.split()) < 3:
        return "Interview question is too short or incomplete."
    if len(q) > 320:
        return "Interview question exceeds concise length limit."

    lines = [ln.strip() for ln in q.splitlines() if ln.strip()]
    if len(lines) > 2:
        return f"Interview question must be at most 2 lines, got {len(lines)}."

    for ln in lines:
        if re.match(r"^(Q?\d+[\).:\-]|[-*•])\s+", ln, flags=re.IGNORECASE):
            return "Interview question must not include numbering or bullet prefixes."

    if "```" in q or re.search(r"(^|\n)\s*#{1,6}\s+", q):
        return "Interview question must not contain markdown formatting."

    if "{" in q or "}" in q or _INTERVIEW_CONTAMINATION_RE.search(q):
        return "Interview question contains leaked instructions, weak-area lists, or evaluation JSON."

    if not q.endswith("?") or q.count("?") != 1:
        return "Interview question must be one complete question ending with '?'."

    norm_q = normalize_question_text(q)
    if not norm_q:
        return "Interview question must contain alphanumeric text."
    if existing_questions is not None and norm_q in existing_questions:
        return "Interview question duplicates a previously asked question."

    return None


def validate_interview_question_payload(
    data: Any,
    *,
    existing_questions: set[str] | None = None,
) -> tuple[str | None, str | None]:
    """Validate structured {'question': '...'} payload and return (clean_question, error)."""
    if not isinstance(data, dict):
        return None, "Interview question payload must be a JSON object."
    if set(data.keys()) != {"question"}:
        extra = sorted(set(data.keys()) - {"question"})
        if extra:
            return None, f"Unexpected keys in interview question payload: {', '.join(extra)}."
        return None, "Interview question payload missing 'question' key."

    err = validate_interview_question_text(
        data.get("question"),
        existing_questions=existing_questions,
    )
    if err is not None:
        return None, err

    clean_q = " ".join(line.strip() for line in data["question"].strip().splitlines() if line.strip())
    return clean_q, None


def normalize_question_text(text: str) -> str:
    """Normalize question text for duplicate detection within and across batches."""
    cleaned = text.strip().lower()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


_PLACEHOLDER_OPTIONS = {"option a", "option b", "option c", "option d"}


def _validate_assessment_common(
    item: Any,
    *,
    idx: int = 1,
    expected_category: str | None = None,
    existing_questions: set[str] | None = None,
) -> str | None:
    if not isinstance(item, dict):
        return f"Question {idx} must be a JSON object."

    question_text = item.get("question")
    if not _is_non_empty_str(question_text):
        return f"Question {idx} must have a non-empty 'question'."

    norm_q = normalize_question_text(question_text)
    if not norm_q:
        return f"Question {idx} must contain alphanumeric question text."
    if existing_questions is not None and norm_q in existing_questions:
        return f"Question {idx} duplicates an earlier question."

    options = item.get("options")
    if not _is_non_empty_str_list(options, exact_len=4):
        return f"Question {idx} must have exactly 4 non-empty options."

    normalized_options: set[str] = set()
    for opt in options:
        stripped_opt = opt.strip()
        lowered_opt = re.sub(r"\s+", " ", stripped_opt.lower())
        if lowered_opt in _PLACEHOLDER_OPTIONS or not re.search(r"[a-z0-9]", lowered_opt):
            return f"Question {idx} options must be meaningful non-placeholder choices."
        normalized_options.add(lowered_opt)

    if len(normalized_options) != 4:
        return f"Question {idx} options must be 4 distinct strings."

    category = item.get("category")
    if category not in ALLOWED_ASSESSMENT_CATEGORIES:
        return f"Question {idx} has invalid category {category!r}."
    if expected_category is not None and category != expected_category:
        return f"Question {idx} category {category!r} does not match expected {expected_category!r}."

    return None


def validate_and_convert_indexed_assessment_item(
    item: Any,
    *,
    idx: int = 1,
    expected_category: str | None = None,
    existing_questions: set[str] | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate an internal index-based MCQ item and convert it to the public answer contract."""
    common_err = _validate_assessment_common(
        item,
        idx=idx,
        expected_category=expected_category,
        existing_questions=existing_questions,
    )
    if common_err is not None:
        return None, common_err

    correct_idx = item.get("correctAnswerIndex")
    if not _is_valid_int(correct_idx, 0, 3):
        return None, f"Question {idx} 'correctAnswerIndex' must be an integer 0..3, got {correct_idx!r}."

    cleaned_options = [opt.strip() for opt in item["options"]]
    converted = {
        "question": item["question"].strip(),
        "options": cleaned_options,
        "answer": cleaned_options[correct_idx],
        "category": item["category"],
    }
    return converted, None


def validate_assessment_item(
    item: Any,
    *,
    idx: int = 1,
    expected_category: str | None = None,
    existing_questions: set[str] | None = None,
) -> str | None:
    """Validate a public MCQ assessment object and check for normalized duplicates."""
    common_err = _validate_assessment_common(
        item,
        idx=idx,
        expected_category=expected_category,
        existing_questions=existing_questions,
    )
    if common_err is not None:
        return common_err

    if "correctAnswerIndex" in item:
        return f"Question {idx} must not expose internal 'correctAnswerIndex'."

    cleaned_options = [opt.strip() for opt in item["options"]]
    answer = item.get("answer")
    if not _is_non_empty_str(answer) or answer.strip() not in cleaned_options:
        return f"Question {idx} 'answer' must match one of its 4 options."

    return None


def _validate_assessment_items(
    data: Any,
    *,
    expected_count: int,
    expected_distribution: dict[str, int] | None = None,
) -> str | None:
    if not isinstance(data, list) or len(data) != expected_count:
        actual = len(data) if isinstance(data, list) else type(data).__name__
        return f"Assessment must be an array of exactly {expected_count} questions, got {actual}."

    seen_questions: set[str] = set()
    category_counts = {cat: 0 for cat in ALLOWED_ASSESSMENT_CATEGORIES}

    for idx, item in enumerate(data, start=1):
        err = validate_assessment_item(item, idx=idx, existing_questions=seen_questions)
        if err is not None:
            return err
        seen_questions.add(normalize_question_text(item["question"]))
        category_counts[item["category"]] += 1

    if expected_distribution is not None and category_counts != expected_distribution:
        return (
            f"Category counts {category_counts} do not match required distribution "
            f"{expected_distribution}."
        )

    return None


def validate_assessment_questions(data: Any) -> str | None:
    """Validate the 10-question assessment array structure, uniqueness, and 4/3/3 distribution."""
    return _validate_assessment_items(
        data,
        expected_count=10,
        expected_distribution={"Technical": 4, "Aptitude": 3, "Communication": 3},
    )


def validate_assessment_batch(data: Any) -> str | None:
    """Validate a 5-question assessment batch structure and option bounds."""
    return _validate_assessment_items(data, expected_count=5)


def _validate_course_module_item(mod: Any, m_idx: int) -> str | None:
    if not isinstance(mod, dict):
        return f"Module {m_idx} must be a JSON object."
    if not _is_valid_int(mod.get("id"), 0):
        return f"Module {m_idx} must have a non-negative integer 'id'."
    for field in ("title", "description"):
        if not _is_non_empty_str(mod.get(field)):
            return f"Module {m_idx} must have a non-empty '{field}'."

    topics = mod.get("topics")
    if not isinstance(topics, list) or len(topics) != 3:
        actual = len(topics) if isinstance(topics, list) else type(topics).__name__
        return f"Module {m_idx} must contain exactly 3 topics, got {actual}."

    for t_idx, topic in enumerate(topics, start=1):
        if not isinstance(topic, dict):
            return f"Module {m_idx} topic {t_idx} must be a JSON object."
        if not _is_valid_int(topic.get("id"), 0):
            return f"Module {m_idx} topic {t_idx} must have a non-negative integer 'id'."
        for field in ("title", "description", "content"):
            if not _is_non_empty_str(topic.get(field)):
                return f"Module {m_idx} topic {t_idx} must have a non-empty '{field}'."
        if not _is_non_empty_str_list(topic.get("examples"), exact_len=2):
            return f"Module {m_idx} topic {t_idx} must have exactly 2 non-empty examples."
        if not _is_non_empty_str_list(topic.get("notes"), exact_len=3):
            return f"Module {m_idx} topic {t_idx} must have exactly 3 non-empty notes."

        quiz = topic.get("quiz")
        if not isinstance(quiz, list) or len(quiz) != 3:
            actual_q = len(quiz) if isinstance(quiz, list) else type(quiz).__name__
            return f"Module {m_idx} topic {t_idx} must have exactly 3 quiz questions, got {actual_q}."
        for q_idx, q in enumerate(quiz, start=1):
            if not isinstance(q, dict):
                return f"M{m_idx}T{t_idx}Q{q_idx} must be a JSON object."
            if not _is_non_empty_str(q.get("question")):
                return f"M{m_idx}T{t_idx}Q{q_idx} must have a non-empty 'question'."
            if not _is_non_empty_str_list(q.get("options"), exact_len=4):
                return f"M{m_idx}T{t_idx}Q{q_idx} must have exactly 4 non-empty options."
            if not _is_valid_int(q.get("correctAnswer"), 0, 3):
                return f"M{m_idx}T{t_idx}Q{q_idx} 'correctAnswer' must be an integer 0..3."

    return None


def validate_course_module(data: Any, *, module_number: int = 1) -> str | None:
    """Validate a single course module object containing 3 topics."""
    return _validate_course_module_item(data, module_number)


def validate_course_modules(data: Any) -> str | None:
    """Validate the 3-module x 3-topic course payload structure and quiz bounds."""
    if not isinstance(data, list) or len(data) != 3:
        actual = len(data) if isinstance(data, list) else type(data).__name__
        return f"Course must contain exactly 3 modules, got {actual}."

    for m_idx, mod in enumerate(data, start=1):
        err = _validate_course_module_item(mod, m_idx)
        if err is not None:
            return err

    return None


def _validate_quiz_options(options: Any, *, label: str) -> str | None:
    if not _is_non_empty_str_list(options, exact_len=4):
        return f"{label} must have exactly 4 non-empty options."
    normalized_options: set[str] = set()
    for opt in options:
        lowered_opt = re.sub(r"\s+", " ", opt.strip().lower())
        if lowered_opt in _PLACEHOLDER_OPTIONS or not re.search(r"[a-z0-9]", lowered_opt):
            return f"{label} options must be meaningful non-placeholder choices."
        normalized_options.add(lowered_opt)
    if len(normalized_options) != 4:
        return f"{label} options must be 4 distinct strings."
    return None


def validate_and_convert_topic_quiz_item(
    item: Any,
    *,
    idx: int = 1,
    existing_questions: set[str] | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate an internal index-based topic quiz item and derive correctAnswer."""
    if not isinstance(item, dict):
        return None, f"Quiz question {idx} must be a JSON object."

    question_text = item.get("question")
    if not _is_non_empty_str(question_text):
        return None, f"Quiz question {idx} must have a non-empty 'question'."

    norm_q = normalize_question_text(question_text)
    if not norm_q:
        return None, f"Quiz question {idx} must contain alphanumeric question text."
    if existing_questions is not None and norm_q in existing_questions:
        return None, f"Quiz question {idx} duplicates an earlier quiz question."

    opt_err = _validate_quiz_options(item.get("options"), label=f"Quiz question {idx}")
    if opt_err is not None:
        return None, opt_err

    correct_idx = item.get("correctAnswerIndex")
    if not _is_valid_int(correct_idx, 0, 3):
        return None, f"Quiz question {idx} 'correctAnswerIndex' must be an integer 0..3, got {correct_idx!r}."

    cleaned_options = [opt.strip() for opt in item["options"]]
    return {
        "question": question_text.strip(),
        "options": cleaned_options,
        "correctAnswer": cleaned_options[correct_idx],
    }, None


def validate_topic_content(data: Any) -> str | None:
    """Validate single-topic content object structure and quiz option consistency."""
    if not isinstance(data, dict):
        return "Topic content must be a JSON object."
    for field in ("title", "content"):
        if not _is_non_empty_str(data.get(field)):
            return f"Topic content must have a non-empty '{field}'."
    for field in ("notes", "examples"):
        if not _is_non_empty_str_list(data.get(field), min_len=1):
            return f"Topic content '{field}' must be a non-empty array of strings."

    quiz = data.get("quiz")
    if not isinstance(quiz, list) or len(quiz) < 1:
        return "Topic content 'quiz' must be a non-empty array."
    seen_questions: set[str] = set()
    for idx, q in enumerate(quiz, start=1):
        if not isinstance(q, dict):
            return f"Quiz question {idx} must be a JSON object."
        if "correctAnswerIndex" in q:
            return f"Quiz question {idx} must not expose internal 'correctAnswerIndex'."
        question_text = q.get("question")
        if not _is_non_empty_str(question_text):
            return f"Quiz question {idx} must have a non-empty 'question'."
        norm_q = normalize_question_text(question_text)
        if norm_q in seen_questions:
            return f"Quiz question {idx} duplicates an earlier quiz question."
        seen_questions.add(norm_q)

        options = q.get("options")
        opt_err = _validate_quiz_options(options, label=f"Quiz question {idx}")
        if opt_err is not None:
            return opt_err

        cleaned_options = [opt.strip() for opt in options]
        correct_answer = q.get("correctAnswer")
        if not _is_non_empty_str(correct_answer) or correct_answer.strip() not in cleaned_options:
            return f"Quiz question {idx} 'correctAnswer' must match one of its 4 options."

    return None


def validate_topic_weak_areas(data: Any) -> str | None:
    """Validate structured topic weak-areas JSON with 1..5 unique concise strings."""
    if not isinstance(data, dict):
        return "Weak areas payload must be a JSON object."
    if "weak_areas" not in data:
        return "Weak areas payload missing 'weak_areas' field."

    items = data.get("weak_areas")
    if not isinstance(items, list) or not (1 <= len(items) <= 5):
        actual = len(items) if isinstance(items, list) else type(items).__name__
        return f"Expected 1 to 5 weak areas, got {actual}."

    seen: set[str] = set()
    for idx, item in enumerate(items, start=1):
        if not _is_non_empty_str(item):
            return f"Weak area {idx} must be a non-empty string."
        stripped = item.strip()
        if "\n" in stripped or "\r" in stripped:
            return f"Weak area {idx} must be a single concise phrase without line breaks."
        if re.match(r"^(\d+[\).:\-]|[-*•])\s+", stripped):
            return f"Weak area {idx} must not include numbering or bullet prefixes."
        if len(stripped) > 160:
            return f"Weak area {idx} exceeds concise phrase length limit."
        lowered = stripped.lower()
        if lowered in seen:
            return f"Weak area {idx} is a duplicate entry."
        seen.add(lowered)

    return None


def parse_weak_areas(raw_text: str) -> tuple[list[str] | None, str | None]:
    """Parse and validate 1..5 non-empty weak-area lines (legacy helper)."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    if not (1 <= len(lines) <= 5):
        return None, f"Expected 1 to 5 weak areas, got {len(lines)}."
    return lines, None


def is_unrecoverable_ai_error(message: str | None) -> bool:
    """Return True for offline, missing-model, CUDA/OOM/HTTP-5xx runtime, or cooldown errors."""
    if not message:
        return False
    lowered = message.lower()
    if (
        "unable to connect to ollama" in lowered
        or "ollama http 404" in lowered
        or "ollama http 5" in lowered
        or "ollama runtime in cooldown" in lowered
        or message == "AI Error: Empty prompt"
    ):
        return True
    return any(
        marker in lowered
        for marker in (
            "cuda error",
            "shared object initialization failed",
            "out of memory",
            "failed to allocate",
            "not enough memory",
            "llama-server",
            "process has terminated",
            "exit status 0x",
            "runner process",
            "signal: killed",
        )
    )


def generate_validated_json(
    ask_fn: Callable[..., str],
    prompt: str,
    *,
    validator: Callable[[Any], str | None],
    temperature: float,
    max_tokens: int,
    num_ctx: int,
    response_format: dict[str, Any],
    timeout: float | None = None,
    priority: int | None = None,
) -> tuple[Any | None, str | None, bool, str]:
    """Call ask_fn, validate JSON + schema in Python, and retry invalid output once.

    Returns (parsed_data, error_message, is_json_syntax_error, last_raw_response).
    """
    current_prompt = prompt
    last_raw = ""

    for attempt in range(2):
        call_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "max_tokens": max_tokens,
            "num_ctx": num_ctx,
            "response_format": response_format,
            "timeout": timeout,
        }
        if priority is not None:
            call_kwargs["priority"] = priority
        raw = ask_fn(
            current_prompt,
            **call_kwargs,
        )
        last_raw = raw or ""

        if not raw or not raw.strip():
            return None, "AI did not return a response", False, last_raw

        if raw.startswith("AI Error"):
            return None, raw, False, last_raw

        cleaned = strip_markdown_fences(raw)
        try:
            parsed = json.loads(cleaned)
        except Exception as exc:
            error_msg = f"Invalid JSON: {exc}"
            if attempt == 0:
                print(f"[AI Retry] attempt=1 failed ({error_msg}); retrying once.")
                current_prompt = (
                    f"{prompt}\n\nIMPORTANT CORRECTION: Your previous response was not valid JSON "
                    f"({exc}). Output ONLY valid raw JSON matching the exact schema."
                )
                continue
            return None, error_msg, True, last_raw

        validation_err = validator(parsed)
        if validation_err is None:
            return parsed, None, False, last_raw

        if attempt == 0:
            print(f"[AI Retry] attempt=1 failed ({validation_err}); retrying once.")
            current_prompt = (
                f"{prompt}\n\nIMPORTANT CORRECTION: Your previous JSON output was rejected "
                f"({validation_err}). Fix that issue strictly without changing field names, "
                "required array lengths, or numeric score ranges, and return ONLY valid JSON."
            )
            continue
        return None, validation_err, False, last_raw

    return None, "AI validation failed.", False, last_raw
