#!/usr/bin/env python3
"""
Progressive concurrency runner for Phase 15.22.

Starts at stage 1 (1 user). Higher stages require:
  LOCUST_APPROVE_STAGE=<N>   where N is the max stage index (1-based) or user count.

Examples:
  python loadtests/run_progressive.py --max-stage 1
  set LOCUST_APPROVE_STAGE=10
  python loadtests/run_progressive.py --max-stage 3

Never auto-runs 25/50/100 without LOCUST_APPROVE_STAGE covering that user count.
Does not target EC2 unless BTCCODE_BASE_URL points there (operator-controlled).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from loadtests.config import PROGRESSIVE_STAGES, load_config  # noqa: E402


def approved_max_users() -> int:
    """Default allow up to 10 users; higher needs LOCUST_APPROVE_STAGE."""
    raw = os.environ.get("LOCUST_APPROVE_STAGE", "").strip()
    if not raw:
        return 10
    if raw.isdigit():
        n = int(raw)
        # Treat as user count if >= 25, else stage index
        if n >= 25:
            return n
        if 1 <= n <= len(PROGRESSIVE_STAGES):
            return PROGRESSIVE_STAGES[n - 1]["users"]
        return n
    return 10


def main() -> int:
    parser = argparse.ArgumentParser(description="Progressive Locust stages")
    parser.add_argument("--max-stage", type=int, default=1, help="1-based stage index to stop at")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cfg = load_config()
    if not cfg.api_key and not args.dry_run:
        print("FAIL: set BTCCODE_API_KEY")
        return 2

    allow_users = approved_max_users()
    stages = PROGRESSIVE_STAGES[: max(1, min(args.max_stage, len(PROGRESSIVE_STAGES)))]

    print(f"base_url={cfg.base_url}")
    print(f"approved_max_users={allow_users} max_stage={args.max_stage}")
    print("Stages >10 users require LOCUST_APPROVE_STAGE covering that concurrency.")

    for i, stage in enumerate(stages, start=1):
        users = int(stage["users"])
        if users > allow_users:
            print(f"SKIP {stage['label']}: users={users} > approved_max_users={allow_users}")
            print("Set LOCUST_APPROVE_STAGE to the user count (e. and. 25) after reviewing resources.")
            break

        cmd = [
            sys.executable,
            "-m",
            "locust",
            "-f",
            str(ROOT / "loadtests" / "locustfile.py"),
            "--host",
            cfg.base_url,
            "--users",
            str(users),
            "--spawn-rate",
            str(stage["spawn_rate"]),
            "--run-time",
            str(stage["run_time"]),
            "--headless",
            "--only-summary",
        ]
        print(f"\n=== Running {stage['label']} users={users} time={stage['run_time']} ===")
        if args.dry_run:
            print(" ".join(cmd))
            continue

        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        # Cap submissions per stage
        env.setdefault("LOCUST_MAX_SUBMISSIONS", str(max(5, users * 2)))
        proc = subprocess.run(cmd, cwd=str(ROOT), env=env)
        if proc.returncode != 0:
            print(f"STOP: stage {stage['label']} exited {proc.returncode}")
            return proc.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
