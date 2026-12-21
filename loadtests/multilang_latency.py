#!/usr/bin/env python3
"""
Sequential multi-language latency probe (one request per language).

Reports unavailable engines as blockers — does not silently skip.

  set BTCCODE_API_KEY=...
  python loadtests/multilang_latency.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from loadtests.payloads import LANGUAGE_PAYLOADS, execute_body  # noqa: E402


def main() -> int:
    base = os.environ.get("BTCCODE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    key = os.environ.get("BTCCODE_API_KEY", "")
    if not key:
        print("FAIL: BTCCODE_API_KEY required")
        return 2

    headers = {"X-API-Key": key, "Accept": "application/json"}
    results = []
    blockers = []

    with httpx.Client(base_url=base, timeout=60.0, headers=headers) as client:
        try:
            live = client.get("/api/v1/health/live")
            if live.status_code >= 400:
                print("TARGET UNREACHABLE")
                return 2
        except Exception as exc:
            print(f"TARGET UNREACHABLE: {type(exc).__name__}")
            return 2

        # Discover runtimes
        rt = client.get("/api/v1/developer/runtimes")
        runtimes = rt.json() if rt.status_code < 400 else {}
        judge0_ok = bool(runtimes.get("judge0_available")) if isinstance(runtimes, dict) else None
        enhanced_ok = bool(runtimes.get("enhanced_available")) if isinstance(runtimes, dict) else None

        for name in LANGUAGE_PAYLOADS:
            needs_enhanced = "runtime_id" in LANGUAGE_PAYLOADS[name]
            if needs_enhanced and enhanced_ok is False:
                blockers.append({"language": name, "reason": "enhanced_unavailable"})
                results.append({"language": name, "skipped": True, "blocker": "enhanced_unavailable"})
                continue
            if not needs_enhanced and name != "python_enhanced" and judge0_ok is False:
                blockers.append({"language": name, "reason": "judge0_unavailable"})
                results.append({"language": name, "skipped": True, "blocker": "judge0_unavailable"})
                continue

            body = execute_body(name)
            t0 = time.perf_counter()
            resp = client.post("/api/v1/developer/execute", json=body)
            http_ms = (time.perf_counter() - t0) * 1000.0
            payload = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            expected = LANGUAGE_PAYLOADS[name].get("expected_output")
            out = (payload.get("output") or "").strip() if isinstance(payload, dict) else ""
            ok = resp.status_code < 400 and payload.get("status") == "Accepted" and (
                expected is None or out == expected
            )
            entry = {
                "language": name,
                "http_status": resp.status_code,
                "http_latency_ms": round(http_ms, 2),
                "engine_status": payload.get("status") if isinstance(payload, dict) else None,
                "execution_time_s": payload.get("execution_time") if isinstance(payload, dict) else None,
                "memory_kb": payload.get("memory_kb") if isinstance(payload, dict) else None,
                "compile_output": payload.get("compile_output") if isinstance(payload, dict) else None,
                "output": out,
                "ok": ok,
            }
            if resp.status_code == 503:
                blockers.append({"language": name, "reason": "engine_unavailable_503"})
            elif not ok:
                blockers.append({"language": name, "reason": "execution_failed", "detail": entry})
            results.append(entry)
            # Respect ~10/min rate limit
            time.sleep(6.5)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": base,
        "judge0_available": judge0_ok,
        "enhanced_available": enhanced_ok,
        "results": results,
        "blockers": blockers,
    }
    out_dir = ROOT / "reports" / "loadtests"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "multilang_latency_latest.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Wrote {path}")
    return 1 if blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
