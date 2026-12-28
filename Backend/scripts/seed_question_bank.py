"""Idempotent CLI seeder for MongoDB assessment_question_bank collection.

Run from project root:
    Backend\\venv\\Scripts\\python.exe Backend\\scripts\\seed_question_bank.py
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.question_bank_service import get_question_bank_coverage, seed_question_bank


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed MongoDB assessment_question_bank idempotently.")
    parser.add_argument(
        "--skip-training-dataset",
        action="store_true",
        help="Seed only Backend/data/question_bank curated records without extracting fine_tuning/dataset JSONL items.",
    )
    args = parser.parse_args()

    result = seed_question_bank(include_training_dataset=not args.skip_training_dataset)
    coverage = get_question_bank_coverage()

    print("=" * 60)
    print("ASSESSMENT QUESTION BANK SEED REPORT")
    print("=" * 60)
    print(f"Prepared records : {result['total_prepared']}")
    print(f"Inserted         : {result['inserted']}")
    print(f"Updated          : {result['updated']}")
    print(f"Skipped invalid  : {result['skipped']}")
    print(f"Total active DB  : {coverage['total_active']}")
    print("\nCategory distribution (active DB):")
    for cat, count in coverage["by_category"].items():
        print(f"  - {cat}: {count}")
    print("\nRole-wise Technical distribution (active DB):")
    for role, count in coverage["by_role_technical"].items():
        print(f"  - {role}: {count}")
    print("\nReview status breakdown (active DB):")
    for status, count in coverage["by_review_status"].items():
        print(f"  - {status}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
