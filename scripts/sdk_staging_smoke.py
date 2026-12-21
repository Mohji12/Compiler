#!/usr/bin/env python3
"""
Phase 15.21 — optional LIVE staging smoke for SDKs.

Requires BTCCODE_API_KEY + BTCCODE_BASE_URL.
Does NOT claim success unless each step returns expected output.
Never prints the API key.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sdks", "python"))

from btccode import BTCCode, CompilerUnavailableError  # noqa: E402


def main() -> int:
    if not os.environ.get("BTCCODE_API_KEY"):
        print("FAIL: BTCCODE_API_KEY not set")
        return 2
    base = os.environ.get("BTCCODE_BASE_URL", "")
    if not base:
        print("FAIL: BTCCODE_BASE_URL not set")
        return 2

    failures = 0
    with BTCCode() as client:
        try:
            health = client.health()
            print(f"health backend={health.backend_status} judge0={health.judge0_status}")
        except Exception as exc:
            print(f"FAIL health: {type(exc).__name__}")
            failures += 1

        try:
            langs = client.languages()
            print(f"languages count={len(langs)}")
            if not langs:
                failures += 1
        except Exception as exc:
            print(f"FAIL languages: {type(exc).__name__}")
            failures += 1

        try:
            runtimes = client.runtimes()
            print(
                f"runtimes default={runtimes.default_runtime_id} "
                f"judge0={runtimes.judge0_available} enhanced={runtimes.enhanced_available}"
            )
        except Exception as exc:
            print(f"FAIL runtimes: {type(exc).__name__}")
            failures += 1

        # Enhanced Python
        try:
            result = client.run(
                language="python",
                source_code="print(6*7)",
                runtime_id="python-enhanced",
            )
            ok = result.status == "Accepted" and (result.output or "").strip() == "42"
            print(f"enhanced_python status={result.status} output={result.output!r} ok={ok}")
            if not ok:
                failures += 1
        except CompilerUnavailableError:
            print("BLOCKER enhanced_python: compiler unavailable")
            failures += 1
        except Exception as exc:
            print(f"FAIL enhanced_python: {type(exc).__name__}: {exc}")
            failures += 1

        # Standard Python via Judge0 (may be blocked on EC2 if Judge0 is down)
        try:
            result = client.run(language="python", source_code="print(40+2)")
            ok = result.status == "Accepted" and (result.output or "").strip() == "42"
            print(f"standard_python status={result.status} output={result.output!r} ok={ok}")
            if not ok:
                print("BLOCKER: Judge0 standard Python did not return expected output")
                failures += 1
        except CompilerUnavailableError:
            print("BLOCKER standard_python: Judge0 unavailable")
            failures += 1
        except Exception as exc:
            print(f"FAIL standard_python: {type(exc).__name__}: {exc}")
            failures += 1

        try:
            usage = client.usage()
            print(f"usage daily remaining={usage.daily.remaining}/{usage.daily.limit}")
        except Exception as exc:
            print(f"FAIL usage: {type(exc).__name__}")
            failures += 1

    print(f"done failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
