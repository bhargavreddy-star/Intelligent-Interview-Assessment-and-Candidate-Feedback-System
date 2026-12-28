"""Curated assessment question bank loader, role resolver, and training-dataset extractor."""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from data.question_bank.shared_aptitude import SHARED_APTITUDE_QUESTIONS
from data.question_bank.shared_communication import SHARED_COMMUNICATION_QUESTIONS
from data.question_bank.technical_data_ai import (
    AI_ENGINEER_QUESTIONS,
    DATA_ANALYST_QUESTIONS,
    DATA_SCIENTIST_QUESTIONS,
)
from data.question_bank.technical_engineering import (
    BACKEND_DEVELOPER_QUESTIONS,
    FRONTEND_DEVELOPER_QUESTIONS,
    FULL_STACK_DEVELOPER_QUESTIONS,
)
from data.question_bank.technical_infra_design import (
    CLOUD_ENGINEER_QUESTIONS,
    CYBER_SECURITY_ENGINEER_QUESTIONS,
    DEVOPS_ENGINEER_QUESTIONS,
    UI_UX_DESIGNER_QUESTIONS,
)
from services.ai_validation import normalize_question_text

SUPPORTED_CAREER_ROLES: tuple[str, ...] = (
    "Frontend Developer",
    "Backend Developer",
    "Full Stack Developer",
    "Data Analyst",
    "Data Scientist",
    "AI Engineer",
    "DevOps Engineer",
    "Cloud Engineer",
    "Cyber Security Engineer",
    "UI/UX Designer",
)

_ROLE_QUESTION_TUPLES: dict[str, list[tuple]] = {
    "Frontend Developer": FRONTEND_DEVELOPER_QUESTIONS,
    "Backend Developer": BACKEND_DEVELOPER_QUESTIONS,
    "Full Stack Developer": FULL_STACK_DEVELOPER_QUESTIONS,
    "Data Analyst": DATA_ANALYST_QUESTIONS,
    "Data Scientist": DATA_SCIENTIST_QUESTIONS,
    "AI Engineer": AI_ENGINEER_QUESTIONS,
    "DevOps Engineer": DEVOPS_ENGINEER_QUESTIONS,
    "Cloud Engineer": CLOUD_ENGINEER_QUESTIONS,
    "Cyber Security Engineer": CYBER_SECURITY_ENGINEER_QUESTIONS,
    "UI/UX Designer": UI_UX_DESIGNER_QUESTIONS,
}

_ROLE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Frontend Developer": (
        "frontend", "front-end", "react", "angular", "vue", "html", "css",
        "javascript", "typescript", "ui developer", "web designer", "tailwind",
        "next.js", "dom", "redux",
    ),
    "Backend Developer": (
        "backend", "back-end", "api", "fastapi", "django", "flask", "node",
        "express", "spring", "java", "python", "sql", "mongodb", "postgres",
        "microservice", "server",
    ),
    "Full Stack Developer": (
        "full stack", "fullstack", "full-stack", "mern", "mean", "software engineer",
        "software developer", "web developer", "product engineer",
    ),
    "Data Analyst": (
        "data analyst", "business analyst", "bi ", "tableau", "power bi", "excel",
        "analytics", "reporting", "kpi", "dashboard",
    ),
    "Data Scientist": (
        "data scientist", "data science", "machine learning", "ml ", "scikit",
        "statistics", "statistical", "predictive", "regression", "classification",
    ),
    "AI Engineer": (
        "ai engineer", "genai", "generative ai", "llm", "rag", "nlp",
        "transformer", "pytorch", "tensorflow", "deep learning", "prompt",
        "langchain", "embeddings",
    ),
    "DevOps Engineer": (
        "devops", "sre", "site reliability", "docker", "kubernetes", "k8s",
        "ci/cd", "jenkins", "github actions", "terraform", "ansible", "linux",
        "platform engineer",
    ),
    "Cloud Engineer": (
        "cloud", "aws", "azure", "gcp", "cloud architect", "serverless",
        "lambda", "vpc", "iam", "s3",
    ),
    "Cyber Security Engineer": (
        "cyber", "security", "secops", "appsec", "pentest", "penetration",
        "ethical hacker", "infosec", "owasp", "cryptography", "soc analyst",
    ),
    "UI/UX Designer": (
        "ui/ux", "ux", "ui designer", "product designer", "figma",
        "wireframe", "prototyping", "usability", "user research", "interaction design",
    ),
}


def resolve_canonical_role(role: str, description: str = "") -> str | None:
    """Resolve user-entered role + skills description to a supported canonical role, if clear."""
    clean_role = (role or "").strip().lower()
    if not clean_role:
        return None

    for canonical in SUPPORTED_CAREER_ROLES:
        if clean_role == canonical.lower():
            return canonical

    combined = f"{clean_role} {(description or '').strip().lower()}"
    best_role: str | None = None
    best_score = 0

    for canonical, keywords in _ROLE_KEYWORDS.items():
        score = 0
        for kw in keywords:
            if kw in clean_role:
                score += 3
            elif kw in combined:
                score += 1
        if score > best_score:
            best_score = score
            best_role = canonical

    return best_role if best_score > 0 else None


def _tuple_to_doc(
    row: tuple,
    *,
    role: str,
    category: str,
    source: str,
    review_status: str,
    now: datetime,
) -> dict[str, Any]:
    qid, domain, topic, difficulty, question, options, correct_idx, explanation = row
    cleaned_options = [str(opt).strip() for opt in options]
    return {
        "question_id": str(qid).strip(),
        "role": role,
        "domain": str(domain).strip(),
        "topic": str(topic).strip(),
        "category": category,
        "difficulty": str(difficulty).strip(),
        "question": str(question).strip(),
        "options": cleaned_options,
        "correctAnswerIndex": int(correct_idx),
        "explanation": str(explanation).strip(),
        "source": source,
        "review_status": review_status,
        "is_active": True,
        "normalized_question": normalize_question_text(str(question)),
        "created_at": now,
        "updated_at": now,
        "usage_count": 0,
    }


def _extract_role_from_training_prompt(prompt_text: str) -> str:
    match = re.search(r"Role:\s*\n([^\n]+)", prompt_text or "")
    if not match:
        return "Full Stack Developer"
    raw_role = match.group(1).strip()
    return resolve_canonical_role(raw_role) or raw_role


def load_training_dataset_assessment_questions(
    *,
    existing_normalized: set[str] | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Extract unique valid assessment MCQs from fine_tuning/dataset/*.jsonl safely."""
    timestamp = now or datetime.utcnow()
    repo_root = Path(__file__).resolve().parents[3]
    dataset_dir = repo_root / "fine_tuning" / "dataset"
    if not dataset_dir.exists():
        return []

    seen = set(existing_normalized or set())
    extracted: list[dict[str, Any]] = []

    for filename in ("train.jsonl", "val.jsonl"):
        path = dataset_dir / filename
        if not path.exists():
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue

        for raw_line in lines:
            if not raw_line.strip():
                continue
            try:
                record = json.loads(raw_line)
            except json.JSONDecodeError:
                continue

            meta = record.get("metadata") or {}
            if meta.get("task") != "assessment_generate":
                continue

            messages = record.get("messages") or []
            if len(messages) < 2:
                continue

            user_content = str(messages[0].get("content") or "")
            assistant_content = str(messages[1].get("content") or "")
            role_hint = _extract_role_from_training_prompt(user_content)
            review_status = str(meta.get("review_status") or "SYNTHETIC_NEEDS_HUMAN_REVIEW").strip().lower()

            try:
                items = json.loads(assistant_content)
            except json.JSONDecodeError:
                continue
            if not isinstance(items, list):
                continue

            for item in items:
                if not isinstance(item, dict):
                    continue
                question_text = str(item.get("question") or "").strip()
                options = item.get("options")
                category = str(item.get("category") or "").strip()
                if not question_text or not isinstance(options, list) or len(options) != 4:
                    continue
                if category not in ("Technical", "Aptitude", "Communication"):
                    continue

                cleaned_opts = [str(opt).strip() for opt in options]
                if len({o.lower() for o in cleaned_opts}) != 4 or any(not o for o in cleaned_opts):
                    continue
                if any(not re.search(r"[a-z0-9]", o.lower()) for o in cleaned_opts):
                    continue

                correct_idx: int | None = None
                if isinstance(item.get("correctAnswerIndex"), int) and not isinstance(item.get("correctAnswerIndex"), bool):
                    if 0 <= item["correctAnswerIndex"] <= 3:
                        correct_idx = item["correctAnswerIndex"]
                elif isinstance(item.get("answer"), str):
                    ans_text = item["answer"].strip()
                    for idx, opt in enumerate(cleaned_opts):
                        if opt == ans_text or opt.lower() == ans_text.lower():
                            correct_idx = idx
                            break

                if correct_idx is None:
                    continue

                norm_q = normalize_question_text(question_text)
                if not norm_q or norm_q in seen:
                    continue
                seen.add(norm_q)

                digest = hashlib.sha256(norm_q.encode("utf-8")).hexdigest()[:12]
                target_role = role_hint if category == "Technical" else "Shared"
                extracted.append(
                    {
                        "question_id": f"ds-{digest}",
                        "role": target_role,
                        "domain": str(meta.get("domain") or target_role).strip(),
                        "topic": "Assessment Dataset",
                        "category": category,
                        "difficulty": "Intermediate",
                        "question": question_text,
                        "options": cleaned_opts,
                        "correctAnswerIndex": correct_idx,
                        "explanation": f"Imported from validated {filename} record; pending human review.",
                        "source": "training_dataset",
                        "review_status": review_status,
                        "is_active": True,
                        "normalized_question": norm_q,
                        "created_at": timestamp,
                        "updated_at": timestamp,
                        "usage_count": 0,
                    }
                )

    return extracted


def load_curated_question_bank(
    *,
    include_training_dataset: bool = True,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return full validated question bank documents ready for seeding or local fallback."""
    timestamp = now or datetime.utcnow()
    docs: list[dict[str, Any]] = []
    seen_norm: set[str] = set()

    for role, rows in _ROLE_QUESTION_TUPLES.items():
        for row in rows:
            doc = _tuple_to_doc(
                row,
                role=role,
                category="Technical",
                source="curated_seed",
                review_status="needs_human_review",
                now=timestamp,
            )
            if doc["normalized_question"] and doc["normalized_question"] not in seen_norm:
                seen_norm.add(doc["normalized_question"])
                docs.append(doc)

    for category, rows in (
        ("Aptitude", SHARED_APTITUDE_QUESTIONS),
        ("Communication", SHARED_COMMUNICATION_QUESTIONS),
    ):
        for row in rows:
            doc = _tuple_to_doc(
                row,
                role="Shared",
                category=category,
                source="curated_seed",
                review_status="needs_human_review",
                now=timestamp,
            )
            if doc["normalized_question"] and doc["normalized_question"] not in seen_norm:
                seen_norm.add(doc["normalized_question"])
                docs.append(doc)

    if include_training_dataset:
        docs.extend(
            load_training_dataset_assessment_questions(
                existing_normalized=seen_norm,
                now=timestamp,
            )
        )

    return docs
