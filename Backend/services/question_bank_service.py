"""Hybrid MongoDB + curated assessment question bank service and background replenisher."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import os
import random
import re
import threading
import time
from typing import Any

from data.question_bank import (
    SUPPORTED_CAREER_ROLES,
    load_curated_question_bank,
    resolve_canonical_role,
)
from database.db import db
from services.ai_validation import (
    ALLOWED_ASSESSMENT_CATEGORIES,
    normalize_question_text,
    validate_and_convert_indexed_assessment_item,
    validate_assessment_questions,
)
from services.ollama_service import (
    PRIORITY_BACKGROUND,
    get_ollama_cooldown_status,
    wait_for_interactive_ollama_idle,
)

question_bank_collection = db["assessment_question_bank"]
assessment_history_collection = db["assessment_question_history"]

REQUIRED_CATEGORY_COUNTS: dict[str, int] = {
    "Technical": 4,
    "Aptitude": 3,
    "Communication": 3,
}

DEFAULT_MIN_TECHNICAL_PER_ROLE = 50
DEFAULT_MIN_APTITUDE = 100
DEFAULT_MIN_COMMUNICATION = 100
MAX_RECENT_HISTORY_PER_USER = 50

_RNG = random.SystemRandom()
_REPLENISH_LOCK = threading.Lock()
_ACTIVE_REPLENISH_KEYS: set[str] = set()
_REPLENISH_FAILURE_UNTIL: dict[str, float] = {}
_REPLENISH_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="qbank-replenish")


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


def get_replenishment_thresholds() -> dict[str, int]:
    """Return configurable minimum active inventory thresholds per category."""
    return {
        "Technical": _get_int_env("QUESTION_BANK_MIN_TECHNICAL", DEFAULT_MIN_TECHNICAL_PER_ROLE),
        "Aptitude": _get_int_env("QUESTION_BANK_MIN_APTITUDE", DEFAULT_MIN_APTITUDE),
        "Communication": _get_int_env("QUESTION_BANK_MIN_COMMUNICATION", DEFAULT_MIN_COMMUNICATION),
    }


def ensure_question_bank_indexes() -> None:
    """Create MongoDB indexes for question bank filtering and duplicate prevention."""
    if hasattr(question_bank_collection, "create_index"):
        try:
            question_bank_collection.create_index("question_id", unique=True)
            question_bank_collection.create_index("normalized_question", unique=True)
            question_bank_collection.create_index(
                [("is_active", 1), ("category", 1), ("role", 1), ("difficulty", 1)]
            )
            question_bank_collection.create_index([("category", 1), ("usage_count", 1)])
        except Exception as exc:
            print("[QuestionBank] Index setup skipped:", type(exc).__name__)

    if hasattr(assessment_history_collection, "create_index"):
        try:
            assessment_history_collection.create_index("user_email", unique=True)
        except Exception as exc:
            print("[QuestionBank] History index setup skipped:", type(exc).__name__)


ensure_question_bank_indexes()


def _matches_query(doc: dict[str, Any], query: dict[str, Any] | None) -> bool:
    for key, val in (query or {}).items():
        doc_val = doc.get(key)
        if isinstance(val, dict) and "$in" in val:
            if doc_val not in val["$in"]:
                return False
        elif doc_val != val:
            return False
    return True


def _iter_docs(coll: Any, query: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if hasattr(coll, "find"):
        return list(coll.find(query or {}))
    docs = getattr(coll, "docs", [])
    return [dict(doc) for doc in docs if _matches_query(doc, query)]


def _upsert_question_doc(coll: Any, doc: dict[str, Any]) -> str:
    """Idempotently insert or update a validated question bank record."""
    norm_q = doc["normalized_question"]
    qid = doc["question_id"]

    existing = coll.find_one({"normalized_question": norm_q})
    if existing is None:
        existing = coll.find_one({"question_id": qid})

    if existing is None:
        to_insert = dict(doc)
        to_insert.setdefault("usage_count", 0)
        coll.insert_one(to_insert)
        return "inserted"

    preserve_review = (
        "human_reviewed"
        if existing.get("review_status") == "human_reviewed"
        else doc["review_status"]
    )
    update_fields = {
        "role": doc["role"],
        "domain": doc["domain"],
        "topic": doc["topic"],
        "category": doc["category"],
        "difficulty": doc["difficulty"],
        "question": doc["question"],
        "options": doc["options"],
        "correctAnswerIndex": doc["correctAnswerIndex"],
        "explanation": doc["explanation"],
        "source": existing.get("source") or doc["source"],
        "review_status": preserve_review,
        "is_active": doc.get("is_active", True),
        "normalized_question": norm_q,
        "updated_at": datetime.utcnow(),
    }
    coll.update_one({"_id": existing["_id"]}, {"$set": update_fields})
    return "updated"


def validate_bank_document(doc: dict[str, Any]) -> str | None:
    """Validate a question bank entry before storage or delivery."""
    if not isinstance(doc, dict):
        return "Question bank entry must be a dict."
    _, err = validate_and_convert_indexed_assessment_item(
        {
            "question": doc.get("question"),
            "options": doc.get("options"),
            "correctAnswerIndex": doc.get("correctAnswerIndex"),
            "category": doc.get("category"),
        }
    )
    if err is not None:
        return err
    if not str(doc.get("role") or "").strip():
        return "Question bank entry missing 'role'."
    return None


def seed_question_bank(*, include_training_dataset: bool = True) -> dict[str, Any]:
    """Idempotently seed MongoDB assessment_question_bank from curated & dataset records."""
    ensure_question_bank_indexes()
    docs = load_curated_question_bank(include_training_dataset=include_training_dataset)

    inserted = 0
    updated = 0
    skipped = 0
    role_distribution: dict[str, int] = {}
    category_distribution: dict[str, int] = {cat: 0 for cat in ALLOWED_ASSESSMENT_CATEGORIES}

    for doc in docs:
        if validate_bank_document(doc) is not None:
            skipped += 1
            continue
        outcome = _upsert_question_doc(question_bank_collection, doc)
        if outcome == "inserted":
            inserted += 1
        elif outcome == "updated":
            updated += 1
        else:
            skipped += 1

        role_key = doc["role"]
        cat_key = doc["category"]
        role_distribution[role_key] = role_distribution.get(role_key, 0) + 1
        category_distribution[cat_key] = category_distribution.get(cat_key, 0) + 1

    return {
        "success": True,
        "total_prepared": len(docs),
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "role_distribution": role_distribution,
        "category_distribution": category_distribution,
    }


def _tokenize_keywords(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9]{2,}", (text or "").lower())}


def _keyword_score(doc: dict[str, Any], target_tokens: set[str]) -> int:
    if not target_tokens:
        return 0
    haystack = " ".join(
        [
            str(doc.get("role") or ""),
            str(doc.get("domain") or ""),
            str(doc.get("topic") or ""),
            str(doc.get("question") or ""),
        ]
    )
    doc_tokens = _tokenize_keywords(haystack)
    return len(target_tokens & doc_tokens)


def _shuffle_options_and_remap(doc: dict[str, Any]) -> dict[str, Any] | None:
    """Validate an internal question doc, shuffle options, and return minimal public dict."""
    converted, err = validate_and_convert_indexed_assessment_item(
        {
            "question": doc.get("question"),
            "options": doc.get("options"),
            "correctAnswerIndex": doc.get("correctAnswerIndex"),
            "category": doc.get("category"),
        }
    )
    if err is not None or converted is None:
        return None

    correct_text = converted["answer"]
    shuffled_options = list(converted["options"])
    _RNG.shuffle(shuffled_options)

    if correct_text not in shuffled_options:
        return None

    return {
        "question": converted["question"],
        "options": shuffled_options,
        "answer": correct_text,
        "category": converted["category"],
    }


def _pick_from_pool(
    pool: list[dict[str, Any]],
    needed: int,
    *,
    recent_ids: set[str],
    recent_norms: set[str],
    selected_norms: set[str],
    target_tokens: set[str] | None = None,
    use_keyword_rank: bool = False,
) -> list[dict[str, Any]]:
    """Select up to `needed` valid unique items, preferring unattempted and balanced difficulties."""
    if needed <= 0 or not pool:
        return []

    # Randomize baseline order before tier sorting so identical usage/score ties shuffle cleanly.
    candidates = list(pool)
    _RNG.shuffle(candidates)

    def _priority_key(doc: dict[str, Any]) -> tuple:
        qid = str(doc.get("question_id") or "")
        norm_q = str(doc.get("normalized_question") or normalize_question_text(str(doc.get("question") or "")))
        is_recent = 1 if (qid in recent_ids or norm_q in recent_norms) else 0
        kw = -_keyword_score(doc, target_tokens or set()) if use_keyword_rank else 0
        usage = int(doc.get("usage_count") or 0)
        return (is_recent, kw, usage)

    candidates.sort(key=_priority_key)

    # Encourage difficulty spread (Beginner / Intermediate / Advanced) among top fresh candidates.
    chosen: list[dict[str, Any]] = []
    chosen_ids: set[str] = set()
    desired_difficulties = ["Beginner", "Intermediate", "Advanced"]

    for diff in desired_difficulties:
        if len(chosen) >= needed:
            break
        for doc in candidates:
            qid = str(doc.get("question_id") or doc.get("question") or "")
            norm_q = str(doc.get("normalized_question") or normalize_question_text(str(doc.get("question") or "")))
            if not norm_q or norm_q in selected_norms or qid in chosen_ids:
                continue
            if doc.get("difficulty") != diff:
                continue
            if validate_bank_document(doc) is not None:
                continue
            chosen.append(doc)
            chosen_ids.add(qid)
            selected_norms.add(norm_q)
            break

    for doc in candidates:
        if len(chosen) >= needed:
            break
        qid = str(doc.get("question_id") or doc.get("question") or "")
        norm_q = str(doc.get("normalized_question") or normalize_question_text(str(doc.get("question") or "")))
        if not norm_q or norm_q in selected_norms or qid in chosen_ids:
            continue
        if validate_bank_document(doc) is not None:
            continue
        chosen.append(doc)
        chosen_ids.add(qid)
        selected_norms.add(norm_q)

    return chosen


def _load_recent_student_history(user_email: str | None) -> tuple[set[str], set[str]]:
    email = (user_email or "").strip().lower()
    if not email:
        return set(), set()
    try:
        doc = assessment_history_collection.find_one({"user_email": email})
    except Exception:
        return set(), set()
    if not doc:
        return set(), set()
    recent_ids = {str(x) for x in (doc.get("recent_question_ids") or []) if x}
    recent_norms = {str(x) for x in (doc.get("recent_normalized_questions") or []) if x}
    return recent_ids, recent_norms


def _record_student_history_and_usage(
    user_email: str | None,
    chosen_docs: list[dict[str, Any]],
) -> None:
    for doc in chosen_docs:
        qid = doc.get("question_id")
        if qid and "_id" in doc:
            try:
                if hasattr(question_bank_collection, "find"):
                    question_bank_collection.update_one(
                        {"question_id": qid},
                        {"$inc": {"usage_count": 1}, "$set": {"updated_at": datetime.utcnow()}},
                    )
                else:
                    question_bank_collection.update_one(
                        {"question_id": qid},
                        {
                            "$set": {
                                "usage_count": int(doc.get("usage_count") or 0) + 1,
                                "updated_at": datetime.utcnow(),
                            }
                        },
                    )
            except Exception:
                pass

    email = (user_email or "").strip().lower()
    if not email:
        return

    new_ids = [str(d["question_id"]) for d in chosen_docs if d.get("question_id")]
    new_norms = [
        str(d.get("normalized_question") or normalize_question_text(str(d.get("question") or "")))
        for d in chosen_docs
        if d.get("question")
    ]

    try:
        existing = assessment_history_collection.find_one({"user_email": email})
        prev_ids = list(existing.get("recent_question_ids") or []) if existing else []
        prev_norms = list(existing.get("recent_normalized_questions") or []) if existing else []

        merged_ids = (prev_ids + [i for i in new_ids if i not in prev_ids])[-MAX_RECENT_HISTORY_PER_USER:]
        merged_norms = (prev_norms + [n for n in new_norms if n not in prev_norms])[-MAX_RECENT_HISTORY_PER_USER:]
        payload = {
            "user_email": email,
            "recent_question_ids": merged_ids,
            "recent_normalized_questions": merged_norms,
            "updated_at": datetime.utcnow(),
        }
        if existing:
            assessment_history_collection.update_one({"user_email": email}, {"$set": payload})
        else:
            assessment_history_collection.insert_one(payload)
    except Exception:
        pass


def select_assessment_questions(
    role: str,
    description: str = "",
    *,
    user_email: str | None = None,
    allow_background_replenish: bool = True,
) -> dict[str, Any]:
    """Select 10 unique 4/3/3 assessment questions rapidly from MongoDB with curated fallback."""
    t0 = time.perf_counter()
    clean_role = (role or "").strip()
    clean_desc = (description or "").strip()
    if not clean_role:
        return {"success": False, "message": "Role is required"}

    canonical_role = resolve_canonical_role(clean_role, clean_desc)
    target_tokens = _tokenize_keywords(f"{clean_role} {clean_desc}")
    recent_ids, recent_norms = _load_recent_student_history(user_email)

    db_active_docs: list[dict[str, Any]] = []
    db_healthy = True
    try:
        db_active_docs = _iter_docs(question_bank_collection, {"is_active": True})
    except Exception as exc:
        db_healthy = False
        print(f"[QuestionBank] MongoDB read failed ({type(exc).__name__}); using curated local fallback.")

    curated_docs = load_curated_question_bank(include_training_dataset=False)

    db_tech = [d for d in db_active_docs if d.get("category") == "Technical"]
    db_apt = [d for d in db_active_docs if d.get("category") == "Aptitude"]
    db_comm = [d for d in db_active_docs if d.get("category") == "Communication"]

    curated_tech = [d for d in curated_docs if d.get("category") == "Technical"]
    curated_apt = [d for d in curated_docs if d.get("category") == "Aptitude"]
    curated_comm = [d for d in curated_docs if d.get("category") == "Communication"]

    selected_norms: set[str] = set()
    chosen_docs: list[dict[str, Any]] = []

    # 1. Technical (4 questions) - exact/canonical role first in DB, then keyword-ranked DB, then curated fallback
    tech_role_key = (canonical_role or clean_role).lower()
    db_exact_tech = [
        d for d in db_tech if (str(d.get("role") or "").strip().lower() == tech_role_key)
    ]
    chosen_tech = _pick_from_pool(
        db_exact_tech,
        REQUIRED_CATEGORY_COUNTS["Technical"],
        recent_ids=recent_ids,
        recent_norms=recent_norms,
        selected_norms=selected_norms,
    )

    if len(chosen_tech) < REQUIRED_CATEGORY_COUNTS["Technical"] and db_tech:
        chosen_tech.extend(
            _pick_from_pool(
                db_tech,
                REQUIRED_CATEGORY_COUNTS["Technical"] - len(chosen_tech),
                recent_ids=recent_ids,
                recent_norms=recent_norms,
                selected_norms=selected_norms,
                target_tokens=target_tokens,
                use_keyword_rank=True,
            )
        )

    if len(chosen_tech) < REQUIRED_CATEGORY_COUNTS["Technical"]:
        curated_exact_tech = [
            d for d in curated_tech if (str(d.get("role") or "").strip().lower() == tech_role_key)
        ]
        if curated_exact_tech:
            chosen_tech.extend(
                _pick_from_pool(
                    curated_exact_tech,
                    REQUIRED_CATEGORY_COUNTS["Technical"] - len(chosen_tech),
                    recent_ids=recent_ids,
                    recent_norms=recent_norms,
                    selected_norms=selected_norms,
                )
            )
        if len(chosen_tech) < REQUIRED_CATEGORY_COUNTS["Technical"]:
            chosen_tech.extend(
                _pick_from_pool(
                    curated_tech,
                    REQUIRED_CATEGORY_COUNTS["Technical"] - len(chosen_tech),
                    recent_ids=recent_ids,
                    recent_norms=recent_norms,
                    selected_norms=selected_norms,
                    target_tokens=target_tokens,
                    use_keyword_rank=True,
                )
            )

    chosen_docs.extend(chosen_tech[: REQUIRED_CATEGORY_COUNTS["Technical"]])

    # 2. Aptitude (3 questions)
    chosen_apt = _pick_from_pool(
        db_apt,
        REQUIRED_CATEGORY_COUNTS["Aptitude"],
        recent_ids=recent_ids,
        recent_norms=recent_norms,
        selected_norms=selected_norms,
    )
    if len(chosen_apt) < REQUIRED_CATEGORY_COUNTS["Aptitude"]:
        chosen_apt.extend(
            _pick_from_pool(
                curated_apt,
                REQUIRED_CATEGORY_COUNTS["Aptitude"] - len(chosen_apt),
                recent_ids=recent_ids,
                recent_norms=recent_norms,
                selected_norms=selected_norms,
            )
        )
    chosen_docs.extend(chosen_apt[: REQUIRED_CATEGORY_COUNTS["Aptitude"]])

    # 3. Communication (3 questions)
    chosen_comm = _pick_from_pool(
        db_comm,
        REQUIRED_CATEGORY_COUNTS["Communication"],
        recent_ids=recent_ids,
        recent_norms=recent_norms,
        selected_norms=selected_norms,
    )
    if len(chosen_comm) < REQUIRED_CATEGORY_COUNTS["Communication"]:
        chosen_comm.extend(
            _pick_from_pool(
                curated_comm,
                REQUIRED_CATEGORY_COUNTS["Communication"] - len(chosen_comm),
                recent_ids=recent_ids,
                recent_norms=recent_norms,
                selected_norms=selected_norms,
            )
        )
    chosen_docs.extend(chosen_comm[: REQUIRED_CATEGORY_COUNTS["Communication"]])

    public_questions: list[dict[str, Any]] = []
    valid_chosen_docs: list[dict[str, Any]] = []
    for doc in chosen_docs:
        public_item = _shuffle_options_and_remap(doc)
        if public_item is not None:
            public_questions.append(public_item)
            valid_chosen_docs.append(doc)

    validation_err = validate_assessment_questions(public_questions)
    if validation_err is not None:
        return {
            "success": False,
            "message": f"Unable to prepare valid assessment questions: {validation_err}",
        }

    if db_healthy:
        _record_student_history_and_usage(user_email, valid_chosen_docs)

    if (
        allow_background_replenish
        and db_healthy
        and hasattr(question_bank_collection, "find")
        and len(db_active_docs) > 0
        and os.getenv("AUTO_REPLENISH_QUESTION_BANK", "1") == "1"
    ):
        thresholds = get_replenishment_thresholds()
        target_role_name = canonical_role or clean_role
        if len(db_exact_tech) < thresholds["Technical"]:
            trigger_background_replenishment(target_role_name, clean_desc, "Technical", count=2)
        elif len(db_apt) < thresholds["Aptitude"]:
            trigger_background_replenishment("Shared", "", "Aptitude", count=2)
        elif len(db_comm) < thresholds["Communication"]:
            trigger_background_replenishment("Shared", "", "Communication", count=2)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    print(
        f"[QuestionBank] Served 10 assessment questions in {elapsed_ms:.1f}ms "
        f"(role={canonical_role or clean_role}, db_pool={len(db_active_docs)})"
    )
    return {
        "success": True,
        "questions": public_questions,
    }


def _store_ai_generated_questions(
    items: list[dict[str, Any]],
    *,
    role: str,
    category: str,
) -> int:
    """Validate and persist AI-generated items to MongoDB with accurate synthetic review status."""
    inserted = 0
    now = datetime.utcnow()
    for item in items:
        converted, err = validate_and_convert_indexed_assessment_item(
            item,
            expected_category=category,
        )
        if err is not None or converted is None:
            continue
        norm_q = normalize_question_text(converted["question"])
        if not norm_q:
            continue
        if question_bank_collection.find_one({"normalized_question": norm_q}) is not None:
            continue

        digest = hashlib.sha256(norm_q.encode("utf-8")).hexdigest()[:12]
        doc = {
            "question_id": f"ai-{category[:3].lower()}-{digest}",
            "role": role if category == "Technical" else "Shared",
            "domain": role if category == "Technical" else category,
            "topic": "AI Replenished",
            "category": category,
            "difficulty": "Intermediate",
            "question": converted["question"],
            "options": converted["options"],
            "correctAnswerIndex": int(item["correctAnswerIndex"]),
            "explanation": "Generated in background by ai-interview-assistant; pending human review.",
            "source": "ollama_ai_generated",
            "review_status": "synthetic_needs_human_review",
            "is_active": True,
            "normalized_question": norm_q,
            "created_at": now,
            "updated_at": now,
            "usage_count": 0,
        }
        try:
            question_bank_collection.insert_one(doc)
            inserted += 1
        except Exception:
            continue
    return inserted


def replenish_question_bank_batch(
    role: str,
    description: str,
    category: str,
    *,
    count: int = 2,
) -> dict[str, Any]:
    """Generate a small validated batch of questions via Ollama and store new unique items."""
    from services.assessment_generation_service import generate_question_bank_batch_with_ai

    cooldown = get_ollama_cooldown_status()
    if cooldown["active"]:
        return {
            "success": False,
            "inserted": 0,
            "message": f"Skipped during Ollama cooldown ({cooldown['reason']}).",
        }

    existing_docs = _iter_docs(question_bank_collection, {"category": category})
    existing_norms = {
        str(d.get("normalized_question") or normalize_question_text(str(d.get("question") or "")))
        for d in existing_docs
        if d.get("question")
    }
    avoid_hints = [str(d.get("question") or "")[:65] for d in existing_docs[-6:]]

    # Yield to any interactive interview / AI workflow first
    wait_for_interactive_ollama_idle(timeout=30.0)

    items, err_msg = generate_question_bank_batch_with_ai(
        role=role,
        description=description,
        category=category,
        count=max(1, min(count, 3)),
        existing_norms=existing_norms,
        avoid_hints=avoid_hints,
        priority=PRIORITY_BACKGROUND,
    )
    if err_msg or not items:
        return {
            "success": False,
            "inserted": 0,
            "message": err_msg or "No valid items generated.",
        }

    inserted = _store_ai_generated_questions(items, role=role, category=category)
    return {
        "success": True,
        "inserted": inserted,
        "generated": len(items),
    }


def _background_replenish_worker(role: str, description: str, category: str, count: int, job_key: str) -> None:
    try:
        res = replenish_question_bank_batch(role, description, category, count=count)
        if not res.get("success"):
            backoff_sec = float(_get_int_env("QUESTION_BANK_REPLENISH_BACKOFF_SECONDS", 120))
            with _REPLENISH_LOCK:
                _REPLENISH_FAILURE_UNTIL[job_key] = time.monotonic() + backoff_sec
            print(f"[QuestionBank BG] Replenish paused for {job_key}: {res.get('message')}")
        else:
            print(f"[QuestionBank BG] Added {res.get('inserted', 0)} new {category} items for {role}.")
    except Exception as exc:
        backoff_sec = float(_get_int_env("QUESTION_BANK_REPLENISH_BACKOFF_SECONDS", 120))
        with _REPLENISH_LOCK:
            _REPLENISH_FAILURE_UNTIL[job_key] = time.monotonic() + backoff_sec
        print(f"[QuestionBank BG] Replenish error for {job_key}: {type(exc).__name__}")
    finally:
        with _REPLENISH_LOCK:
            _ACTIVE_REPLENISH_KEYS.discard(job_key)


def trigger_background_replenishment(
    role: str,
    description: str,
    category: str,
    *,
    count: int = 2,
) -> bool:
    """Schedule bounded background replenishment unless already active or in failure backoff."""
    cooldown = get_ollama_cooldown_status()
    if cooldown["active"]:
        return False

    job_key = f"{category}:{(role or 'Shared').strip().lower()}"
    with _REPLENISH_LOCK:
        if job_key in _ACTIVE_REPLENISH_KEYS:
            return False
        if time.monotonic() < _REPLENISH_FAILURE_UNTIL.get(job_key, 0.0):
            return False
        _ACTIVE_REPLENISH_KEYS.add(job_key)

    _REPLENISH_EXECUTOR.submit(
        _background_replenish_worker,
        role,
        description,
        category,
        count,
        job_key,
    )
    return True


def get_question_bank_coverage() -> dict[str, Any]:
    """Return inventory counts per category and role from MongoDB."""
    docs = _iter_docs(question_bank_collection, {"is_active": True})
    by_category: dict[str, int] = {cat: 0 for cat in ALLOWED_ASSESSMENT_CATEGORIES}
    by_role: dict[str, int] = {role: 0 for role in SUPPORTED_CAREER_ROLES}
    by_review_status: dict[str, int] = {}

    for doc in docs:
        cat = doc.get("category")
        if cat in by_category:
            by_category[cat] += 1
        role = doc.get("role")
        if cat == "Technical" and role:
            by_role[role] = by_role.get(role, 0) + 1
        status = str(doc.get("review_status") or "unknown")
        by_review_status[status] = by_review_status.get(status, 0) + 1

    return {
        "total_active": len(docs),
        "by_category": by_category,
        "by_role_technical": by_role,
        "by_review_status": by_review_status,
    }
