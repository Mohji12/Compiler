#!/usr/bin/env python3
"""
Phase 16 — production / staging smoke suite.

Never fabricates pass. Reports failed / skipped / blocked separately.

  set BTCCODE_BASE_URL=https://compiler.xzintix.com   # or http://127.0.0.1:8080
  set BTCCODE_API_KEY=...                             # optional for developer checks
  python scripts/production_smoke.py
  python scripts/production_smoke.py --quick
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="Skip slow execute/multilang")
    parser.add_argument("--json-out", default=str(ROOT / "reports" / "production_smoke_latest.json"))
    args = parser.parse_args()

    base = os.environ.get("BTCCODE_BASE_URL", "http://127.0.0.1:8080").rstrip("/")
    key = os.environ.get("BTCCODE_API_KEY", "")
    headers = {"X-API-Key": key, "Accept": "application/json"} if key else {}

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": base,
        "scheme": urlparse(base).scheme,
        "passed": [],
        "failed": [],
        "skipped": [],
        "blocked": [],
    }

    def ok(name: str, detail=None):
        report["passed"].append({"name": name, "detail": detail})

    def fail(name: str, detail=None):
        report["failed"].append({"name": name, "detail": detail})

    def skip(name: str, reason: str):
        report["skipped"].append({"name": name, "reason": reason})

    def block(name: str, reason: str):
        report["blocked"].append({"name": name, "reason": reason})

    # Domain / HTTPS notes
    if urlparse(base).scheme == "https":
        ok("https_scheme", base)
    else:
        skip("https_scheme", "BASE_URL is not https — expected for production domain launch")

    try:
        with httpx.Client(base_url=base, timeout=30.0, follow_redirects=True) as client:
            # Frontend / healthz
            try:
                r = client.get("/healthz")
                (ok if r.status_code == 200 else fail)("frontend_healthz", r.status_code)
            except Exception as exc:
                fail("frontend_healthz", type(exc).__name__)
                _write(report, args.json_out)
                print(json.dumps(report, indent=2))
                return 2

            try:
                r = client.get("/")
                (ok if r.status_code == 200 else fail)("frontend_root", r.status_code)
            except Exception as exc:
                fail("frontend_root", type(exc).__name__)

            # Backend liveness / readiness
            for path, name in (
                ("/api/v1/health/live", "backend_live"),
                ("/api/v1/health/ready", "backend_ready"),
            ):
                try:
                    r = client.get(path)
                    if r.status_code == 200:
                        ok(name, r.json() if r.headers.get("content-type", "").startswith("application/json") else r.status_code)
                    else:
                        fail(name, r.status_code)
                except Exception as exc:
                    fail(name, type(exc).__name__)

            if not key:
                skip("developer_api", "BTCCODE_API_KEY not set")
            else:
                # Languages / runtimes
                for path, name in (
                    ("/api/v1/developer/languages", "languages"),
                    ("/api/v1/developer/runtimes", "runtimes"),
                    ("/api/v1/developer/usage", "usage"),
                ):
                    r = client.get(path, headers=headers)
                    if r.status_code == 200:
                        ok(name)
                    elif r.status_code == 401:
                        fail(name, "unauthorized")
                    else:
                        fail(name, r.status_code)

                if args.quick:
                    skip("execute_python", "--quick")
                    skip("execute_enhanced", "--quick")
                else:
                    # Standard python
                    t0 = time.perf_counter()
                    r = client.post(
                        "/api/v1/developer/execute",
                        headers=headers,
                        json={"language_id": 71, "source_code": "print(40+2)", "stdin": ""},
                    )
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    if r.status_code == 503:
                        block("execute_python", "Judge0/engine unavailable")
                    elif r.status_code >= 400:
                        fail("execute_python", {"status": r.status_code, "body": _safe(r)})
                    else:
                        body = r.json()
                        if body.get("status") == "Accepted" and (body.get("output") or "").strip() == "42":
                            ok("execute_python", {"http_ms": ms, "execution_time": body.get("execution_time")})
                        else:
                            fail("execute_python", body)

                    # Enhanced
                    r = client.post(
                        "/api/v1/developer/execute",
                        headers=headers,
                        json={
                            "language_id": 71,
                            "runtime_id": "python-enhanced",
                            "source_code": "print(40+2)",
                            "stdin": "",
                        },
                    )
                    if r.status_code == 503:
                        block("execute_enhanced", "enhanced unavailable")
                    elif r.status_code >= 400:
                        # May be disabled in production — treat 400 with clear message as blocked/skip
                        detail = _safe(r)
                        if "not enabled" in str(detail).lower() or "unavailable" in str(detail).lower():
                            block("execute_enhanced", detail)
                        else:
                            fail("execute_enhanced", detail)
                    else:
                        body = r.json()
                        if body.get("status") == "Accepted" and (body.get("output") or "").strip() == "42":
                            ok("execute_enhanced")
                        else:
                            fail("execute_enhanced", body)

                # Packages search (no install)
                r = client.get("/api/v1/packages/search", headers=headers, params={"q": "numpy"})
                (ok if r.status_code == 200 else fail)("packages_search", r.status_code)

            # Auth endpoints exist (no credential stuffing)
            r = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "x"})
            if r.status_code in (401, 403, 429):
                ok("auth_login_rejects_invalid", r.status_code)
            else:
                fail("auth_login_rejects_invalid", r.status_code)

    except Exception as exc:
        fail("client", type(exc).__name__)

    _write(report, args.json_out)
    print(json.dumps(report, indent=2))
    print(
        f"summary passed={len(report['passed'])} failed={len(report['failed'])} "
        f"skipped={len(report['skipped'])} blocked={len(report['blocked'])}"
    )
    return 1 if report["failed"] else 0


def _safe(resp: httpx.Response):
    try:
        return resp.json()
    except Exception:
        return resp.text[:200]


def _write(report: dict, path: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
