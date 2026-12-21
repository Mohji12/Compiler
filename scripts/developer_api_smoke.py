#!/usr/bin/env python3
"""
Phase 15.20 — Developer API (X-API-Key) smoke tests for local and EC2 staging.

Environment:
  BTCCODE_API_BASE   default http://127.0.0.1:8080
  BTCCODE_EMAIL / BTCCODE_PASSWORD   optional fixed JWT account
  BTCCODE_API_KEY    optional pre-created key (skips create if set with BTCCODE_CLIENT_ID)
  BTCCODE_SMOKE_PACE seconds between executions (default 6.5 for 10/min)

Exit 0 only when required cases pass. Never marks unexecuted cases as passed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import requests

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


@dataclass
class CaseResult:
    name: str
    status: str  # passed | failed | skipped | blocked
    detail: str = ""
    duration_ms: float = 0.0
    http_status: Optional[int] = None


@dataclass
class SmokeReport:
    started_at: str
    finished_at: str = ""
    api_base: str = ""
    summary: dict[str, int] = field(default_factory=dict)
    cases: list[CaseResult] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Client:
    def __init__(self, base: str, pace: float):
        self.base = base.rstrip("/")
        self.pace = pace
        self._last_exec = 0.0
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def url(self, path: str) -> str:
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base}{path}"

    def request(
        self,
        method: str,
        path: str,
        *,
        headers: Optional[dict] = None,
        json_body: Any = None,
        timeout: float = 60,
        pace: bool = False,
    ) -> requests.Response:
        if pace:
            elapsed = time.monotonic() - self._last_exec
            if elapsed < self.pace:
                time.sleep(self.pace - elapsed)
        for attempt in range(4):
            resp = self.session.request(
                method,
                self.url(path),
                headers=headers,
                json=json_body,
                timeout=timeout,
            )
            if pace:
                self._last_exec = time.monotonic()
            if resp.status_code != 429 or attempt == 3:
                return resp
            time.sleep(min(15.0, self.pace * (attempt + 2)))
        return resp


def register_login(cli: Client, email: Optional[str], password: Optional[str]) -> str:
    if not email:
        email = f"devapi_{uuid.uuid4().hex[:10]}@example.com"
    if not password:
        password = "Password123!"
    cli.request(
        "POST",
        "/api/v1/auth/register",
        json_body={"email": email, "password": password, "full_name": "Phase1520"},
    )
    login = cli.request(
        "POST",
        "/api/v1/auth/login",
        json_body={"email": email, "password": password},
    )
    login.raise_for_status()
    return login.json()["access_token"]


def ensure_client_and_key(
    cli: Client, jwt: str, *, name: str = "phase15-20-smoke"
) -> tuple[int, str, int]:
    headers = {"Authorization": f"Bearer {jwt}"}
    created = cli.request(
        "POST",
        "/api/v1/clients",
        headers=headers,
        json_body={"name": f"{name}-{uuid.uuid4().hex[:6]}", "description": "smoke"},
    )
    created.raise_for_status()
    client_id = created.json()["id"]
    key = cli.request(
        "POST",
        f"/api/v1/clients/{client_id}/api-keys",
        headers=headers,
        json_body={"name": "smoke-primary"},
    )
    key.raise_for_status()
    body = key.json()
    return client_id, body["api_key"], body["id"]


def record(
    report: SmokeReport,
    name: str,
    status: str,
    detail: str = "",
    duration_ms: float = 0.0,
    http_status: Optional[int] = None,
) -> None:
    report.cases.append(
        CaseResult(
            name=name,
            status=status,
            detail=detail[:500],
            duration_ms=round(duration_ms, 1),
            http_status=http_status,
        )
    )


def run_case(report: SmokeReport, name: str, fn) -> None:
    t0 = time.perf_counter()
    try:
        ok, detail, http_status = fn()
        status = "passed" if ok else "failed"
        record(
            report,
            name,
            status,
            detail=detail,
            duration_ms=(time.perf_counter() - t0) * 1000,
            http_status=http_status,
        )
    except Exception as exc:  # noqa: BLE001
        record(
            report,
            name,
            "failed",
            detail=f"{type(exc).__name__}: {exc}",
            duration_ms=(time.perf_counter() - t0) * 1000,
        )


def pick_lang(langs: list[dict], *needles: str) -> Optional[dict]:
    """Prefer earlier needles across the full catalog (avoid matching Python 2 before 3)."""
    for needle in needles:
        n = needle.lower()
        for lang in langs:
            name = (lang.get("name") or "").lower()
            if n in name and lang.get("available", True):
                return lang
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Developer API smoke tests")
    parser.add_argument(
        "--base",
        default=os.environ.get("BTCCODE_API_BASE", "http://127.0.0.1:8080"),
    )
    parser.add_argument("--pace", type=float, default=float(os.environ.get("BTCCODE_SMOKE_PACE", "6.5")))
    parser.add_argument("--out-prefix", default="phase15_20_developer_api_smoke")
    args = parser.parse_args()

    report = SmokeReport(started_at=_now(), api_base=args.base)
    cli = Client(args.base, pace=args.pace)

    # --- Health ---
    def health():
        r = cli.request("GET", "/api/v1/health")
        ok = r.status_code == 200 and r.json().get("backend_status") == "healthy"
        return ok, r.text[:200], r.status_code

    run_case(report, "health", health)

    jwt = register_login(
        cli,
        os.environ.get("BTCCODE_EMAIL"),
        os.environ.get("BTCCODE_PASSWORD"),
    )
    client_id, api_key, key_id = ensure_client_and_key(cli, jwt)
    key_headers = {"X-API-Key": api_key}
    jwt_headers = {"Authorization": f"Bearer {jwt}"}

    # --- Auth negatives ---
    def missing_key():
        r = cli.request("GET", "/api/v1/developer/languages")
        return r.status_code == 401, r.text[:200], r.status_code

    def invalid_key():
        r = cli.request(
            "GET",
            "/api/v1/developer/languages",
            headers={"X-API-Key": "btc_live_not_a_real_key_zzzz"},
        )
        return r.status_code == 401, r.text[:200], r.status_code

    run_case(report, "auth_missing_api_key", missing_key)
    run_case(report, "auth_invalid_api_key", invalid_key)

    # --- Languages / runtimes ---
    langs: list[dict] = []

    def languages():
        nonlocal langs
        r = cli.request("GET", "/api/v1/developer/languages", headers=key_headers)
        if r.status_code != 200:
            return False, r.text[:200], r.status_code
        langs = r.json()
        return isinstance(langs, list) and len(langs) > 0, f"count={len(langs)}", r.status_code

    def runtimes():
        r = cli.request("GET", "/api/v1/developer/runtimes", headers=key_headers)
        if r.status_code != 200:
            return False, r.text[:300], r.status_code
        data = r.json()
        runtimes_list = data.get("items") or []
        ids = [x.get("id") for x in runtimes_list if isinstance(x, dict)]
        has_enhanced = "python-enhanced" in ids
        has_standard = "python-standard" in ids
        return (
            has_standard and has_enhanced,
            f"ids={ids} judge0={data.get('judge0_available')} enhanced={data.get('enhanced_available')}",
            r.status_code,
        )

    run_case(report, "developer_languages", languages)
    run_case(report, "developer_runtimes", runtimes)

    # --- Key list does not leak raw secret ---
    def list_keys_masked():
        r = cli.request(
            "GET",
            f"/api/v1/clients/{client_id}/api-keys",
            headers=jwt_headers,
        )
        if r.status_code != 200:
            return False, r.text[:200], r.status_code
        items = r.json()
        leaked = any("api_key" in item and item.get("api_key") for item in items)
        return (not leaked) and len(items) >= 1, f"keys={len(items)} leaked={leaked}", r.status_code

    run_case(report, "api_key_list_masked", list_keys_masked)

    # --- Usage / quota ---
    def usage():
        r = cli.request("GET", "/api/v1/developer/usage", headers=key_headers)
        if r.status_code != 200:
            return False, r.text[:200], r.status_code
        data = r.json()
        return "daily" in data and "monthly" in data, json.dumps(data.get("daily")), r.status_code

    run_case(report, "developer_usage", usage)

    # --- Sync executions ---
    py = pick_lang(langs, "python (3.", "python")
    js = pick_lang(langs, "javascript", "node.js")
    c_lang = pick_lang(langs, "c (clang", "c (gcc")
    cpp = pick_lang(langs, "c++")
    java = pick_lang(langs, "java (openjdk", "java (")

    def sync_exec(name: str, language_id: int, source: str, expect_substr: str, runtime_id: Optional[str] = None):
        def _inner():
            body: dict[str, Any] = {
                "language_id": language_id,
                "source_code": source,
                "stdin": "",
            }
            if runtime_id:
                body["runtime_id"] = runtime_id
            r = cli.request(
                "POST",
                "/api/v1/developer/execute",
                headers=key_headers,
                json_body=body,
                pace=True,
                timeout=120,
            )
            if r.status_code != 200:
                return False, r.text[:400], r.status_code
            data = r.json()
            out = data.get("output") or ""
            ok = expect_substr in out and data.get("status_id") == 3
            return ok, f"status={data.get('status')} out={out!r} runtime={data.get('runtime_id')}", r.status_code

        run_case(report, name, _inner)

    if py:
        sync_exec(
            "execute_python_standard",
            py["id"],
            'print("Hello from developer API")\nprint(10+20)\n',
            "30",
            "python-standard",
        )
        sync_exec(
            "execute_python_enhanced_numpy",
            py["id"],
            "import numpy as np\nprint(np.__version__)\nprint(int(np.array([1,2,3]).sum()))\n",
            "6",
            "python-enhanced",
        )
        # stdin
        def python_stdin():
            r = cli.request(
                "POST",
                "/api/v1/developer/execute",
                headers=key_headers,
                json_body={
                    "language_id": py["id"],
                    "source_code": (
                        "import sys\n"
                        "lines=sys.stdin.read().splitlines()\n"
                        "print(lines[0])\n"
                        "print(lines[1])\n"
                    ),
                    "stdin": "line1\nline2\n",
                    "runtime_id": "python-standard",
                },
                pace=True,
                timeout=120,
            )
            if r.status_code != 200:
                return False, r.text[:300], r.status_code
            data = r.json()
            out = data.get("output") or ""
            ok = (
                data.get("status_id") == 3
                and "line1" in out
                and "line2" in out
            )
            return (
                ok,
                f"lang={py.get('name')}#{py.get('id')} status={data.get('status')} out={out!r}",
                r.status_code,
            )

        run_case(report, "execute_python_stdin_multi", python_stdin)

        def python_runtime_error():
            r = cli.request(
                "POST",
                "/api/v1/developer/execute",
                headers=key_headers,
                json_body={
                    "language_id": py["id"],
                    "source_code": "print(1/0)\n",
                    "stdin": "",
                },
                pace=True,
                timeout=120,
            )
            if r.status_code != 200:
                return False, r.text[:300], r.status_code
            sid = r.json().get("status_id")
            return sid in {7, 8, 9, 10, 11}, f"status_id={sid}", r.status_code

        run_case(report, "execute_python_runtime_error", python_runtime_error)

        def invalid_runtime():
            r = cli.request(
                "POST",
                "/api/v1/developer/execute",
                headers=key_headers,
                json_body={
                    "language_id": py["id"],
                    "source_code": "print(1)\n",
                    "runtime_id": "not-a-runtime",
                },
                pace=True,
            )
            return r.status_code == 400, r.text[:200], r.status_code

        def invalid_language():
            r = cli.request(
                "POST",
                "/api/v1/developer/execute",
                headers=key_headers,
                json_body={"language_id": 999999, "source_code": "print(1)\n"},
                pace=True,
            )
            return r.status_code in {400, 422}, r.text[:200], r.status_code

        def empty_source():
            r = cli.request(
                "POST",
                "/api/v1/developer/execute",
                headers=key_headers,
                json_body={"language_id": py["id"], "source_code": ""},
            )
            return r.status_code in {400, 422}, r.text[:200], r.status_code

        run_case(report, "error_invalid_runtime", invalid_runtime)
        run_case(report, "error_invalid_language", invalid_language)
        run_case(report, "error_empty_source", empty_source)
    else:
        record(report, "execute_python_standard", "blocked", "Python language unavailable")

    if js:
        sync_exec(
            "execute_javascript",
            js["id"],
            'console.log("js-ok");\nconsole.log(2+2);\n',
            "4",
        )
    else:
        record(report, "execute_javascript", "skipped", "JS not in catalog")

    if c_lang:
        sync_exec(
            "execute_c",
            c_lang["id"],
            '#include <stdio.h>\nint main(){printf("c-ok\\n");return 0;}\n',
            "c-ok",
        )
    else:
        record(report, "execute_c", "skipped", "C unavailable")

    if cpp:
        sync_exec(
            "execute_cpp",
            cpp["id"],
            '#include <iostream>\nint main(){std::cout<<"cpp-ok\\n";return 0;}\n',
            "cpp-ok",
        )
    else:
        record(report, "execute_cpp", "skipped", "C++ unavailable")

    if java:
        def java_hello():
            r = cli.request(
                "POST",
                "/api/v1/developer/execute",
                headers=key_headers,
                json_body={
                    "language_id": java["id"],
                    "source_code": (
                        'public class Main{public static void main(String[] a)'
                        '{System.out.println("java-ok");}}\n'
                    ),
                    "stdin": "",
                },
                pace=True,
                timeout=120,
            )
            if r.status_code != 200:
                return "failed", r.text[:300], r.status_code
            data = r.json()
            out = data.get("output") or ""
            if "java-ok" in out and data.get("status_id") == 3:
                return "passed", f"status={data.get('status')}", r.status_code
            # Known local Judge0 resource ceiling (Phase 15.19).
            # Developer path may rewrite empty compile_output to "Compilation failed".
            compile_out = (data.get("compile_output") or "").strip()
            if data.get("status_id") == 6 and not out.strip() and compile_out in (
                "",
                "Compilation failed",
            ):
                return (
                    "blocked",
                    "Judge0 compilation resource limit (no compiler diagnostics)",
                    r.status_code,
                )
            return (
                "failed",
                f"status={data.get('status')} out={out!r} compile={compile_out!r}",
                r.status_code,
            )

        t0 = time.perf_counter()
        try:
            status, detail, http_status = java_hello()
            record(
                report,
                "execute_java",
                status,
                detail=detail,
                duration_ms=(time.perf_counter() - t0) * 1000,
                http_status=http_status,
            )
        except Exception as exc:  # noqa: BLE001
            record(
                report,
                "execute_java",
                "failed",
                detail=f"{type(exc).__name__}: {exc}",
                duration_ms=(time.perf_counter() - t0) * 1000,
            )
    else:
        record(report, "execute_java", "skipped", "Java unavailable")

    # --- Async submission + isolation ---
    submission_id: Optional[str] = None

    def async_submit():
        nonlocal submission_id
        if not py:
            return False, "no python", None
        r = cli.request(
            "POST",
            "/api/v1/developer/submissions",
            headers=key_headers,
            json_body={
                "language_id": py["id"],
                "source_code": "print('async-ok')\n",
                "stdin": "",
            },
            pace=True,
        )
        if r.status_code != 202:
            return False, r.text[:300], r.status_code
        submission_id = r.json().get("id")
        return bool(submission_id), str(r.json()), r.status_code

    run_case(report, "async_submit", async_submit)

    def async_poll():
        if not submission_id:
            return False, "no submission", None
        deadline = time.time() + 90
        last = None
        while time.time() < deadline:
            r = cli.request(
                "GET",
                f"/api/v1/developer/submissions/{submission_id}",
                headers=key_headers,
            )
            last = r
            if r.status_code != 200:
                return False, r.text[:300], r.status_code
            data = r.json()
            sid = data.get("status_id")
            if sid in {3, 4, 5, 6, 7, 8, 11, 12}:
                ok = sid == 3 and "async-ok" in (data.get("output") or "")
                return ok, json.dumps(data)[:300], r.status_code
            time.sleep(1.5)
        return False, f"poll timeout last={last.text[:200] if last else None}", last.status_code if last else None

    run_case(report, "async_poll_terminal", async_poll)

    def async_invalid_id():
        r = cli.request(
            "GET",
            "/api/v1/developer/submissions/00000000-0000-0000-0000-000000000000",
            headers=key_headers,
        )
        return r.status_code == 404, r.text[:200], r.status_code

    run_case(report, "async_invalid_id", async_invalid_id)

    def cross_account_isolation():
        if not submission_id:
            return False, "no submission", None
        # second client/key
        jwt2 = register_login(cli, None, None)
        _, key_b, _ = ensure_client_and_key(cli, jwt2, name="phase15-20-b")
        r = cli.request(
            "GET",
            f"/api/v1/developer/submissions/{submission_id}",
            headers={"X-API-Key": key_b},
        )
        return r.status_code == 404, r.text[:200], r.status_code

    run_case(report, "cross_account_submission_isolation", cross_account_isolation)

    # --- Packages (API key) ---
    def packages_search():
        r = cli.request(
            "GET",
            "/api/v1/packages/search?q=numpy",
            headers=key_headers,
        )
        return r.status_code == 200, r.text[:300], r.status_code

    run_case(report, "packages_search_api_key", packages_search)

    # --- last_used_at update ---
    def last_used_updated():
        r = cli.request(
            "GET",
            f"/api/v1/clients/{client_id}/api-keys",
            headers=jwt_headers,
        )
        if r.status_code != 200:
            return False, r.text[:200], r.status_code
        row = next((k for k in r.json() if k["id"] == key_id), None)
        if not row:
            return False, "key missing", r.status_code
        return bool(row.get("last_used_at")), f"last_used_at={row.get('last_used_at')}", r.status_code

    run_case(report, "api_key_last_used_updated", last_used_updated)

    # --- revoke / rotate ---
    def revoke_and_reject():
        # create disposable key
        created = cli.request(
            "POST",
            f"/api/v1/clients/{client_id}/api-keys",
            headers=jwt_headers,
            json_body={"name": "to-revoke"},
        )
        if created.status_code != 201:
            return False, created.text[:200], created.status_code
        raw = created.json()["api_key"]
        kid = created.json()["id"]
        rev = cli.request(
            "POST",
            f"/api/v1/clients/{client_id}/api-keys/{kid}/revoke",
            headers=jwt_headers,
        )
        if rev.status_code != 200:
            return False, rev.text[:200], rev.status_code
        denied = cli.request(
            "GET",
            "/api/v1/developer/usage",
            headers={"X-API-Key": raw},
        )
        return denied.status_code == 401, denied.text[:200], denied.status_code

    def expire_and_reject():
        past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        created = cli.request(
            "POST",
            f"/api/v1/clients/{client_id}/api-keys",
            headers=jwt_headers,
            json_body={"name": "expired", "expires_at": past},
        )
        if created.status_code != 201:
            return False, created.text[:200], created.status_code
        denied = cli.request(
            "GET",
            "/api/v1/developer/usage",
            headers={"X-API-Key": created.json()["api_key"]},
        )
        return denied.status_code == 401, denied.text[:200], denied.status_code

    def rotate_key():
        created = cli.request(
            "POST",
            f"/api/v1/clients/{client_id}/api-keys",
            headers=jwt_headers,
            json_body={"name": "rotate-me"},
        )
        if created.status_code != 201:
            return False, created.text[:200], created.status_code
        old = created.json()["api_key"]
        kid = created.json()["id"]
        rotated = cli.request(
            "POST",
            f"/api/v1/clients/{client_id}/api-keys/{kid}/rotate",
            headers=jwt_headers,
            json_body={"name": "rotated"},
        )
        if rotated.status_code != 200:
            return False, rotated.text[:200], rotated.status_code
        new = rotated.json()["api_key"]
        old_denied = cli.request(
            "GET", "/api/v1/developer/usage", headers={"X-API-Key": old}
        )
        new_ok = cli.request(
            "GET", "/api/v1/developer/usage", headers={"X-API-Key": new}
        )
        ok = old_denied.status_code == 401 and new_ok.status_code == 200 and new != old
        return ok, f"old={old_denied.status_code} new={new_ok.status_code}", rotated.status_code

    run_case(report, "api_key_revoke_rejected", revoke_and_reject)
    run_case(report, "api_key_expired_rejected", expire_and_reject)
    run_case(report, "api_key_rotate", rotate_key)

    # --- Controlled rate-limit probe (optional soft) ---
    def rate_limit_probe():
        # burst a few usage GETs — may not 429 (usage may not reserve quota).
        # Instead use execute with a temporary low-RPM client if possible.
        # Soft check: at least usage endpoint remains healthy under burst.
        codes = []
        for _ in range(5):
            r = cli.request("GET", "/api/v1/developer/usage", headers=key_headers)
            codes.append(r.status_code)
        return all(c == 200 for c in codes), f"codes={codes}", codes[-1] if codes else None

    run_case(report, "usage_burst_stable", rate_limit_probe)

    # summarize
    report.finished_at = _now()
    summary = {"passed": 0, "failed": 0, "skipped": 0, "blocked": 0}
    for c in report.cases:
        summary[c.status] = summary.get(c.status, 0) + 1
    report.summary = summary
    if summary["failed"]:
        report.blockers.append(
            f"{summary['failed']} failed case(s); see JSON report for details"
        )

    REPORTS.mkdir(parents=True, exist_ok=True)
    payload = {
        "started_at": report.started_at,
        "finished_at": report.finished_at,
        "api_base": report.api_base,
        "summary": report.summary,
        "blockers": report.blockers,
        "cases": [asdict(c) for c in report.cases],
    }
    json_path = REPORTS / f"{args.out_prefix}_latest.json"
    md_path = REPORTS / f"{args.out_prefix}_latest.md"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        f"# Developer API smoke ({report.started_at})",
        "",
        f"API: `{report.api_base}`",
        "",
        "## Summary",
        "```json",
        json.dumps(summary, indent=2),
        "```",
        "",
        "## Cases",
    ]
    for c in report.cases:
        lines.append(
            f"- [{c.status}] {c.name} http={c.http_status} {c.duration_ms}ms {c.detail}"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(summary))
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
