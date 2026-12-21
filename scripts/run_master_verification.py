#!/usr/bin/env python3
"""Master verification runner — select suites explicitly; never defaults to remote prod."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SUITES = {
    "unit-backend": ["python", "-m", "pytest", "tests/", "-q", "--tb=line"],
    "unit-auth-security": [
        "python",
        "-m",
        "pytest",
        "tests/test_platform_auth.py",
        "tests/test_security_phase15_23.py",
        "tests/test_admin_rbac.py",
        "-q",
    ],
    "unit-embed-assessment": [
        "python",
        "-m",
        "pytest",
        "tests/test_embed_phase17.py",
        "tests/test_assessment_phase18.py",
        "-q",
    ],
    "sdk-python": ["python", "-m", "pytest", "sdks/python/tests/", "-q"],
    "sdk-js": ["npm", "test"],
    "sdk-embed": ["npm", "test"],
}


def main() -> int:
    parser = argparse.ArgumentParser(description="btcCode Studio master verification")
    parser.add_argument(
        "--suite",
        action="append",
        choices=list(SUITES) + ["all-local"],
        required=True,
        help="Suite to run (repeatable). Use all-local for offline unit suites only.",
    )
    parser.add_argument(
        "--remote",
        default="",
        help="Optional base URL for live smoke (must be set explicitly; never assumed).",
    )
    args = parser.parse_args()
    suites = args.suite
    if "all-local" in suites:
        suites = ["unit-backend", "sdk-python"]

    failed = 0
    for name in suites:
        cmd = SUITES[name]
        cwd = ROOT
        if name == "sdk-js":
            cwd = ROOT / "sdks" / "javascript"
        elif name == "sdk-embed":
            cwd = ROOT / "sdks" / "embed-js"
        print(f"\n=== {name} ===")
        proc = subprocess.run(cmd, cwd=cwd)
        if proc.returncode != 0:
            failed += 1
            print(f"FAIL {name}")
        else:
            print(f"PASS {name}")

    if args.remote:
        print(
            f"\nRemote URL provided ({args.remote}) — run scripts/production_smoke.py "
            "manually with explicit env; not invoked by default."
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
