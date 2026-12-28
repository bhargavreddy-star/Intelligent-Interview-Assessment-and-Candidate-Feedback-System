"""Measure assessment retrieval latency (min, avg, max) across multiple runs.

Run from project root:
    Backend\\venv\\Scripts\\python.exe Backend\\scripts\\benchmark_assessment_latency.py --runs 30
"""

from __future__ import annotations

import argparse
from pathlib import Path
import statistics
import sys
import time
from types import SimpleNamespace

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from data.question_bank import SUPPORTED_CAREER_ROLES
from services.assessment_generation_service import generate_assessment_questions


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark assessment retrieval latency.")
    parser.add_argument("--runs", type=int, default=30, help="Number of retrieval iterations (default: 30).")
    args = parser.parse_args()

    latencies_ms: list[float] = []
    for i in range(args.runs):
        role = SUPPORTED_CAREER_ROLES[i % len(SUPPORTED_CAREER_ROLES)]
        t0 = time.perf_counter()
        res = generate_assessment_questions(
            SimpleNamespace(role=role, description=f"{role} core skills"),
            user_email=f"bench_{i % 3}@example.com",
        )
        dt_ms = (time.perf_counter() - t0) * 1000.0
        if not res.get("success") or len(res.get("questions", [])) != 10:
            print(f"FAILED on iteration {i + 1} ({role}): {res}")
            return 1
        latencies_ms.append(dt_ms)

    avg_ms = statistics.mean(latencies_ms)
    min_ms = min(latencies_ms)
    max_ms = max(latencies_ms)

    print("=" * 60)
    print("ASSESSMENT RETRIEVAL LATENCY BENCHMARK")
    print("=" * 60)
    print(f"Runs completed : {len(latencies_ms)}")
    print(f"Min latency    : {min_ms:.2f} ms")
    print(f"Avg latency    : {avg_ms:.2f} ms")
    print(f"Max latency    : {max_ms:.2f} ms")
    print(f"Under 3000 ms  : {max_ms < 3000.0}")
    return 0 if max_ms < 3000.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
