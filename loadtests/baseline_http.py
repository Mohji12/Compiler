#!/usr/bin/env python3
"""
Single-client baseline latency probe (not Locust).

Measures API round-trip latency for read endpoints and optionally one execute.
Separates HTTP wait from Judge0 execution_time when the execute response includes it.

Usage:
  set BTCCODE_API_KEY=...
  set BTCCODE_BASE_URL=http://127.0.0.1:8000
  python loadtests/baseline_http.py
  python loadtests/baseline_http.py --execute
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def timed(client: httpx.Client, method: str, url: str, **kwargs) -> dict:
    t0 = time.perf_counter()
    try:
        resp = client.request(method, url, **kwargs)
        ms = (time.perf_counter() - t0) * 1000.0
        return {
            "ok": resp.status_code < 400,
            "status": resp.status_code,
            "latency_ms": round(ms, 2),
            "body": resp.json() if resp.headers.get("content-type", "").startswith("application/json") else None,
        }
    except Exception as exc:
        ms = (time.perf_counter() - t0) * 1000.0
        return {"ok": False, "status": 0, "latency_ms": round(ms, 2), "error": type(exc).__name__}


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * p
    f = int(k)
    c = min(f + 1, len(s) - 1)
    if f == c:
        return s[f]
    return s[f] + (s[c] - s[f]) * (k - f)


def summarize(name: str, samples: list[dict]) -> dict:
    lat = [s["latency_ms"] for s in samples]
    errs = sum(1 for s in samples if not s.get("ok"))
    return {
        "name": name,
        "samples": len(samples),
        "errors": errs,
        "error_rate": round(errs / max(len(samples), 1), 4),
        "avg_ms": round(statistics.mean(lat), 2) if lat else None,
        "median_ms": round(statistics.median(lat), 2) if lat else None,
        "p95_ms": round(percentile(lat, 0.95), 2) if lat else None,
        "p99_ms": round(percentile(lat, 0.99), 2) if lat else None,
        "min_ms": round(min(lat), 2) if lat else None,
        "max_ms": round(max(lat), 2) if lat else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--execute", action="store_true", help="Include one bounded python execute")
    parser.add_argument("--enhanced", action="store_true")
    args = parser.parse_args()

    base = os.environ.get("BTCCODE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    key = os.environ.get("BTCCODE_API_KEY", "")
    headers = {"X-API-Key": key, "Accept": "application/json"} if key else {}

    report: dict = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": base,
        "api_key_present": bool(key),
        "repeats": args.repeats,
        "endpoints": [],
        "execute": None,
        "status": "incomplete",
    }

    try:
        with httpx.Client(base_url=base, timeout=30.0) as client:
            live = timed(client, "GET", "/api/v1/health/live")
            if not live.get("ok"):
                report["status"] = "target_unreachable"
                report["probe"] = live
                _write(report)
                print("TARGET UNREACHABLE — no fabricated metrics.")
                print(json.dumps(live, indent=2))
                return 2

            suites = [
                ("health", "GET", "/api/v1/health", {}),
                ("health_live", "GET", "/api/v1/health/live", {}),
            ]
            if key:
                suites.extend(
                    [
                        ("languages", "GET", "/api/v1/developer/languages", {"headers": headers}),
                        ("runtimes", "GET", "/api/v1/developer/runtimes", {"headers": headers}),
                        ("usage", "GET", "/api/v1/developer/usage", {"headers": headers}),
                        ("packages_search", "GET", "/api/v1/packages/search", {"headers": headers, "params": {"q": "numpy"}}),
                    ]
                )
            else:
                report["notes"] = ["BTCCODE_API_KEY missing — developer endpoints skipped"]

            for name, method, path, kw in suites:
                samples = [timed(client, method, path, **kw) for _ in range(args.repeats)]
                report["endpoints"].append(summarize(name, samples))

            if args.execute:
                if not key:
                    report["execute"] = {"skipped": True, "reason": "no_api_key"}
                else:
                    body = {
                        "language_id": 71,
                        "source_code": "print(40+2)",
                        "stdin": "",
                    }
                    if args.enhanced:
                        body["runtime_id"] = "python-enhanced"
                    result = timed(client, "POST", "/api/v1/developer/execute", headers=headers, json=body)
                    exec_time = None
                    if isinstance(result.get("body"), dict):
                        exec_time = result["body"].get("execution_time")
                    report["execute"] = {
                        "http_latency_ms": result.get("latency_ms"),
                        "http_ok": result.get("ok"),
                        "status_code": result.get("status"),
                        "engine_execution_time_s": exec_time,
                        "response_status": (result.get("body") or {}).get("status")
                        if isinstance(result.get("body"), dict)
                        else None,
                        "output": (result.get("body") or {}).get("output")
                        if isinstance(result.get("body"), dict)
                        else None,
                        "note": "http_latency_ms includes queue+compile+execute; engine_execution_time_s is Judge0/Enhanced field when present",
                    }

            report["status"] = "ok"
    except Exception as exc:
        report["status"] = "error"
        report["error"] = type(exc).__name__

    path = _write(report)
    print(json.dumps(report, indent=2))
    print(f"Wrote {path}")
    return 0 if report["status"] == "ok" else 2


def _write(report: dict) -> Path:
    out = ROOT / "reports" / "loadtests"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "baseline_http_latest.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    raise SystemExit(main())
