"""Offline dataset quality, coverage, and math verifier for the curated question bank.

Run from project root:
    Backend\\venv\\Scripts\\python.exe Backend\\scripts\\validate_question_bank.py
"""

from __future__ import annotations

from collections import Counter
import math
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from data.question_bank import SUPPORTED_CAREER_ROLES, load_curated_question_bank
from services.ai_validation import validate_and_convert_indexed_assessment_item


def _verify_aptitude_math(by_id: dict[str, dict]) -> list[str]:
    """Independently compute and assert exact quantitative aptitude answer texts."""
    checks: dict[str, str] = {
        "apt-001": str(int((45 / 0.25) * 0.40)),
        "apt-002": "4% decrease",
        "apt-003": f"{round(215 / 250 * 100)}%",
        "apt-004": f"{round((10 - 8) / 8 * 100)}%",
        "apt-005": f"${round(170 / 0.85)}",
        "apt-006": f"{round((920 - 800) / 800 * 100)}%",
        "apt-007": f"${round(270 / 0.90)}",
        "apt-008": f"{round(1.40 * 0.90 * 100 - 100)}%",
        "apt-009": str(int(64 * 5 / (3 + 5))),
        "apt-010": str(int(180 * 3 / (2 + 3 + 4))),
        "apt-011": f"{int(60 * 7 / 10 - 60 * 3 / 10)} liters",
        "apt-012": str(5 * 78),
        "apt-013": str(5 * 74 - 4 * 70),
        "apt-014": f"{round((20 * 75 + 30 * 85) / 50)}%",
        "apt-015": str((1 + 3 + 5 + 7 + 9) // 5),
        "apt-016": f"{round(1 / (1 / 12 + 1 / 24))} days",
        "apt-017": f"{(6 * 10) // 15} hours",
        "apt-018": f"{round(1 / (1 / 6 - 1 / 12))} hours",
        "apt-019": f"{round((1 - 4 / 10) * 15)} days",
        "apt-020": str((45 // 3) * 14),
        "apt-021": f"{240 // 3} km/h",
        "apt-022": f"{72 * 5 // 18} m/s",
        "apt-023": f"{150 // (54 * 5 // 18)} seconds",
        "apt-024": f"{round(120 / (60 / 30 + 60 / 60))} km/h",
        "apt-025": f"{100 // (12 + 13)} hours",
        "apt-026": f"${(2000 * 6 * 3) // 100}",
        "apt-027": "$1,210" if round(1000 * (1.10 ** 2)) == 1210 else "ERR",
        "apt-028": f"${round(5000 * (0.10 ** 2))}",
        "apt-029": "1/2",
        "apt-030": "2/5",
        "apt-031": "3/4",
        "apt-032": "4/13",
        "apt-033": str(math.factorial(4)),
        "apt-034": str(math.comb(6, 2)),
        "apt-035": str(4 ** 3),
        "apt-036": str(math.factorial(4) // math.factorial(2)),
        "apt-037": "6 years",
        "apt-038": f"{(32 - 6) // 2} years",
        "apt-039": str(math.lcm(12, 18)),
        "apt-040": str(math.gcd(36, 84)),
        "apt-041": str((2 ** 10) % 7),
        "apt-043": str(2 * ((25 - 7) // 3) - 1),
        "apt-044": str(10 ** 2 - 2 * 21),
        "apt-045": f"{((36 // 2) - 7) * 7} sq cm",
        "apt-046": f"{round((1.5 ** 2 - 1) * 100)}%",
        "apt-047": str(int(150 / 60 * 40)),
        "apt-048": f"{420 // 12} seconds",
        "apt-049": f"{(4500 // 15)} seconds",
        "apt-050": str(50 - (32 + 28 - 15)),
        "apt-073": "Friday",
        "apt-074": str(sum(1 for y in range(2001, 2021) if y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))),
        "apt-077": str(int("10110", 2)),
        "apt-078": str(2 ** 8),
        "apt-081": str((40 + 55 + 65 + 80) // 4),
        "apt-082": f"{round((52000 - 40000) / 40000 * 100)}%",
        "apt-083": str(int(200 * (100 - 45 - 25 - 20) / 100)),
        "apt-084": f"{(90 * 10 + 10 * 110) // 100} ms",
        "apt-085": f"${round(3000 * 0.08 + 2000 * 0.13)}",
        "apt-086": f"${round(700 * (1 / 10) / (1 / 10 + 1 / 15))}",
        "apt-087": f"{45 // (12 + 3)} hours",
        "apt-088": f"{36 // (12 - 3)} hours",
        "apt-089": str(int((12 / (4 * 2)) * 8 * 3)),
        "apt-090": str(sum(range(1, 11))),
        "apt-091": str(4 + 7 * 5),
        "apt-098": str(3 * 3 * 3),
        "apt-099": "1/36",
        "apt-100": str(int((80 * 0.25) * 0.50)),
    }
    errors: list[str] = []
    for qid, expected_answer in checks.items():
        doc = by_id.get(qid)
        if not doc:
            errors.append(f"Missing expected math question {qid}")
            continue
        actual = doc["options"][doc["correctAnswerIndex"]]
        if actual != expected_answer:
            errors.append(f"{qid}: expected answer {expected_answer!r}, got {actual!r}")
    return errors


def validate_bank(*, include_training_dataset: bool = True) -> tuple[bool, dict]:
    docs = load_curated_question_bank(include_training_dataset=include_training_dataset)
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_norms: set[str] = set()
    cat_counts: Counter = Counter()
    role_counts: Counter = Counter()
    idx_counts: Counter = Counter()
    review_counts: Counter = Counter()
    by_id: dict[str, dict] = {}

    for pos, doc in enumerate(docs, start=1):
        qid = doc.get("question_id", "")
        if not qid or qid in seen_ids:
            errors.append(f"Row {pos}: duplicate or empty question_id {qid!r}")
        seen_ids.add(qid)
        by_id[qid] = doc

        norm_q = doc.get("normalized_question", "")
        if not norm_q or norm_q in seen_norms:
            errors.append(f"Row {pos} ({qid}): duplicate or empty normalized_question")
        seen_norms.add(norm_q)

        converted, err = validate_and_convert_indexed_assessment_item(
            {
                "question": doc.get("question"),
                "options": doc.get("options"),
                "correctAnswerIndex": doc.get("correctAnswerIndex"),
                "category": doc.get("category"),
            },
            idx=pos,
        )
        if err or converted is None:
            errors.append(f"{qid}: {err}")
        if not str(doc.get("explanation") or "").strip():
            errors.append(f"{qid}: missing explanation")
        if doc.get("review_status") == "human_reviewed":
            errors.append(f"{qid}: unreviewed seed must not be falsely labeled 'human_reviewed'")

        cat_counts[doc["category"]] += 1
        if doc["category"] == "Technical":
            role_counts[doc["role"]] += 1
        idx_counts[doc["correctAnswerIndex"]] += 1
        review_counts[doc["review_status"]] += 1

    for role in SUPPORTED_CAREER_ROLES:
        if role_counts[role] < 50:
            errors.append(f"Role {role!r} has only {role_counts[role]} technical questions (need >= 50).")
    if cat_counts["Aptitude"] < 100:
        errors.append(f"Aptitude count is {cat_counts['Aptitude']} (need >= 100).")
    if cat_counts["Communication"] < 100:
        errors.append(f"Communication count is {cat_counts['Communication']} (need >= 100).")

    errors.extend(_verify_aptitude_math(by_id))

    summary = {
        "total": len(docs),
        "categories": dict(cat_counts),
        "roles_technical": dict(role_counts),
        "answer_index_balance": dict(sorted(idx_counts.items())),
        "review_statuses": dict(review_counts),
        "errors": errors,
    }
    return len(errors) == 0, summary


def main() -> int:
    ok, summary = validate_bank(include_training_dataset=True)
    print("=" * 60)
    print("QUESTION BANK VALIDATION REPORT")
    print("=" * 60)
    print(f"Total validated records : {summary['total']}")
    print(f"Categories              : {summary['categories']}")
    print(f"Answer index balance    : {summary['answer_index_balance']}")
    print(f"Review statuses         : {summary['review_statuses']}")
    print("Technical coverage per supported role:")
    for role in SUPPORTED_CAREER_ROLES:
        print(f"  - {role}: {summary['roles_technical'].get(role, 0)}")

    if not ok:
        print(f"\nFAILED with {len(summary['errors'])} error(s):")
        for err in summary["errors"][:25]:
            print(f"  * {err}")
        return 1

    print("\nALL VALIDATION AND MATH CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
