"""Explicit maintenance script to replenish assessment_question_bank via local Ollama.

Run from project root:
    Backend\\venv\\Scripts\\python.exe Backend\\scripts\\replenish_question_bank.py --role "Backend Developer" --category Technical --count 2
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.question_bank_service import (
    get_question_bank_coverage,
    replenish_question_bank_batch,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validated question-bank batches using Ollama.")
    parser.add_argument("--role", default="Backend Developer", help="Target career role for Technical questions.")
    parser.add_argument("--description", default="Core practical concepts", help="Role skills hint.")
    parser.add_argument(
        "--category",
        default="Technical",
        choices=("Technical", "Aptitude", "Communication"),
        help="Target question category.",
    )
    parser.add_argument("--count", type=int, default=2, help="Questions per batch (1..3).")
    args = parser.parse_args()

    res = replenish_question_bank_batch(
        args.role,
        args.description,
        args.category,
        count=args.count,
    )
    print("Replenish result:", res)
    print("Current coverage:", get_question_bank_coverage()["by_category"])
    return 0 if res.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
