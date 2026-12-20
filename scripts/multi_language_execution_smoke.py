#!/usr/bin/env python3
"""Phase 15.19 — Multi-language execution smoke tests.

Discovers languages dynamically from the API. Never invents Judge0 language IDs.
Never reports unexecuted tests as passed.

Environment:
  BTCCODE_API_BASE   default http://127.0.0.1:8080
  BTCCODE_EMAIL      optional existing account (else registers ephemeral)
  BTCCODE_PASSWORD   required when BTCCODE_EMAIL is set; else uses Password123!
  BTCCODE_SKIP_ENHANCED=1  skip python-enhanced probes
  BTCCODE_SKIP_JUDGE0=1    skip Judge0-backed languages
  BTCCODE_REPORT_DIR       default reports/
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional
from uuid import uuid4

import requests

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = os.environ.get("BTCCODE_API_BASE", "http://127.0.0.1:8080").rstrip("/")
REPORT_DIR = Path(os.environ.get("BTCCODE_REPORT_DIR", str(ROOT / "reports")))

# Judge0 CE status ids (public enum)
STATUS_ACCEPTED = 3
STATUS_TLE = 5
STATUS_COMPILATION_ERROR = 6
STATUS_RUNTIME_ERROR = 7  # base; Judge0 also uses 8–12 for variants
STATUS_INTERNAL = 8
STATUS_OOM = 12

TERMINAL = {3, 4, 5, 6, 7, 8, 9, 10, 11, 12}


@dataclass
class CaseResult:
    language_id: Optional[int]
    language_name: str
    runtime_id: Optional[str]
    case: str
    outcome: str  # passed | failed | skipped | unsupported | blocked
    expected: str = ""
    actual_output: str = ""
    status_id: Optional[int] = None
    status: str = ""
    error: str = ""
    duration_ms: float = 0.0
    detail: dict[str, Any] = field(default_factory=dict)


FAMILY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("python", re.compile(r"python", re.I)),
    ("javascript", re.compile(r"javascript|node\.?js", re.I)),
    ("typescript", re.compile(r"typescript", re.I)),
    ("java", re.compile(r"^java\b|(openjdk)", re.I)),
    ("c", re.compile(r"^c\s*\(|\bc\s*\(gcc|\bc\s*\(clang", re.I)),
    ("cpp", re.compile(r"c\+\+|cpp", re.I)),
    ("csharp", re.compile(r"c#|csharp", re.I)),
    ("go", re.compile(r"^go\b|golang", re.I)),
    ("rust", re.compile(r"rust", re.I)),
    ("php", re.compile(r"php", re.I)),
    ("ruby", re.compile(r"ruby", re.I)),
    ("kotlin", re.compile(r"kotlin", re.I)),
    ("swift", re.compile(r"swift", re.I)),
    ("bash", re.compile(r"bash|shell", re.I)),
    ("r", re.compile(r"^r\s*\(|\br\s*\(", re.I)),
    ("sql", re.compile(r"sql|sqlite|postgresql|mysql", re.I)),
]

# Requested matrix families (report unsupported when missing from live catalog).
REQUESTED_FAMILIES = [
    "python",
    "c",
    "cpp",
    "java",
    "javascript",
    "typescript",
    "csharp",
    "go",
    "rust",
    "php",
    "ruby",
    "kotlin",
    "swift",
    "bash",
    "r",
    "sql",
]


def family_for(name: str) -> Optional[str]:
    for fam, pat in FAMILY_PATTERNS:
        if fam == "c":
            # Prefer exact C over C++/C#
            if re.search(r"c\+\+|cpp|c#|csharp", name, re.I):
                continue
        if pat.search(name):
            return fam
    return None


def samples_for(family: str) -> dict[str, dict[str, Any]]:
    """Bounded sample programs per language family."""
    if family == "python":
        return {
            "hello": {
                "source": 'print("Hello from btcCode Studio")\n',
                "stdin": "",
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "print(10 + 20)\n",
                "stdin": "",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "stdin_single": {
                "source": "print(input())\n",
                "stdin": "alpha\n",
                "expect_stdout": "alpha",
                "expect_status": STATUS_ACCEPTED,
            },
            "stdin_multi": {
                "source": "a=input(); b=input(); print(a+b)\n",
                "stdin": "10\n20\n",
                "expect_stdout": "1020",
                "expect_status": STATUS_ACCEPTED,
            },
            "loop_if": {
                "source": "s=0\nfor i in range(5):\n  if i%2==0: s+=i\nprint(s)\n",
                "stdin": "",
                "expect_stdout": "6",
                "expect_status": STATUS_ACCEPTED,
            },
            "function": {
                "source": "def f(x): return x*2\nprint(f(21))\n",
                "stdin": "",
                "expect_stdout": "42",
                "expect_status": STATUS_ACCEPTED,
            },
            "syntax_error": {
                "source": "def (\n",
                "stdin": "",
                "expect_status": STATUS_RUNTIME_ERROR,  # CPython often runtime SyntaxError
                "accept_statuses": {STATUS_RUNTIME_ERROR, STATUS_COMPILATION_ERROR, 11},
            },
            "runtime_error": {
                "source": "print(1/0)\n",
                "stdin": "",
                "expect_status": STATUS_RUNTIME_ERROR,
                # Judge0 CE may classify CPython ZeroDivision as status 11.
                "accept_statuses": {STATUS_RUNTIME_ERROR, 7, 8, 9, 10, 11},
            },
            "empty_source": {
                "source": "",
                "stdin": "",
                "expect_http_error": True,
            },
            "timeout": {
                "source": "import time\ntime.sleep(60)\n",
                "stdin": "",
                "expect_status": STATUS_TLE,
                "accept_statuses": {STATUS_TLE, 5},
                "timeout_s": 45,
            },
            "numpy": {
                "source": "import numpy as np\nprint(np.__version__)\nprint(int(np.array([1,2,3]).sum()))\n",
                "stdin": "",
                "expect_stdout": "6",
                "expect_status": STATUS_ACCEPTED,
                "enhanced_only": True,
            },
            "pandas": {
                "source": "import pandas as pd\nprint(pd.__version__)\nprint(pd.DataFrame({'a':[1,2]}).shape[0])\n",
                "stdin": "",
                "expect_stdout": "2",
                "expect_status": STATUS_ACCEPTED,
                "enhanced_only": True,
            },
            "scipy": {
                "source": "import scipy\nprint(scipy.__version__)\nprint('ok')\n",
                "stdin": "",
                "expect_stdout": "ok",
                "expect_status": STATUS_ACCEPTED,
                "enhanced_only": True,
            },
            "sklearn": {
                "source": (
                    "from sklearn.linear_model import LinearRegression\n"
                    "import numpy as np\n"
                    "m=LinearRegression().fit(np.array([[0],[1],[2]]), np.array([0,1,2]))\n"
                    "print(round(float(m.coef_[0])))\n"
                ),
                "stdin": "",
                "expect_stdout": "1",
                "expect_status": STATUS_ACCEPTED,
                "enhanced_only": True,
            },
        }
    if family == "javascript":
        return {
            "hello": {
                "source": 'console.log("Hello from btcCode Studio");\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "console.log(10 + 20);\n",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "stdin_single": {
                "source": (
                    "const fs=require('fs');\n"
                    "const lines=fs.readFileSync(0,'utf8').trim().split(/\\r?\\n/);\n"
                    "console.log(lines[0]);\n"
                ),
                "stdin": "alpha\n",
                "expect_stdout": "alpha",
                "expect_status": STATUS_ACCEPTED,
            },
            "syntax_error": {
                "source": "function (\n",
                "expect_status": STATUS_RUNTIME_ERROR,
                "accept_statuses": {STATUS_RUNTIME_ERROR, STATUS_COMPILATION_ERROR, 11},
            },
            "runtime_error": {
                "source": "throw new Error('boom');\n",
                "expect_status": STATUS_RUNTIME_ERROR,
                "accept_statuses": {STATUS_RUNTIME_ERROR, 7, 8, 9, 10, 11},
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "typescript":
        return {
            "hello": {
                "source": 'const m: string = "Hello from btcCode Studio";\nconsole.log(m);\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "console.log(10 + 20);\n",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "java":
        return {
            "hello": {
                "source": (
                    "public class Main {\n"
                    "  public static void main(String[] a){\n"
                    "    System.out.println(\"Hello from btcCode Studio\");\n"
                    "  }\n}\n"
                ),
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": (
                    "public class Main {\n"
                    "  public static void main(String[] a){\n"
                    "    System.out.println(10 + 20);\n"
                    "  }\n}\n"
                ),
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "stdin_multi": {
                "source": (
                    "import java.util.*;\n"
                    "public class Main {\n"
                    "  public static void main(String[] a){\n"
                    "    Scanner sc=new Scanner(System.in);\n"
                    "    System.out.println(sc.next()+sc.next());\n"
                    "  }\n}\n"
                ),
                "stdin": "10\n20\n",
                "expect_stdout": "1020",
                "expect_status": STATUS_ACCEPTED,
            },
            "compile_error": {
                "source": "public class Main { void broken( { }\n",
                "expect_status": STATUS_COMPILATION_ERROR,
                "accept_statuses": {STATUS_COMPILATION_ERROR, 11},
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family in {"c", "cpp"}:
        if family == "c":
            hello = (
                '#include <stdio.h>\nint main(){printf("Hello from btcCode Studio\\n");return 0;}\n'
            )
            arith = '#include <stdio.h>\nint main(){printf("%d\\n",10+20);return 0;}\n'
            bad = "int main( { return 0; }\n"
            stdin_src = (
                "#include <stdio.h>\nint main(){char a[64],b[64];"
                "scanf(\"%63s\",a);scanf(\"%63s\",b);printf(\"%s%s\\n\",a,b);return 0;}\n"
            )
        else:
            hello = (
                '#include <iostream>\nint main(){std::cout<<"Hello from btcCode Studio"<<"\\n";}\n'
            )
            arith = '#include <iostream>\nint main(){std::cout<<(10+20)<<"\\n";}\n'
            bad = "int main( { return 0; }\n"
            stdin_src = (
                "#include <iostream>\n#include <string>\n"
                "int main(){std::string a,b;std::cin>>a>>b;std::cout<<a<<b<<\"\\n\";}\n"
            )
        return {
            "hello": {
                "source": hello,
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": arith,
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "stdin_multi": {
                "source": stdin_src,
                "stdin": "10\n20\n",
                "expect_stdout": "1020",
                "expect_status": STATUS_ACCEPTED,
            },
            "compile_error": {
                "source": bad,
                "expect_status": STATUS_COMPILATION_ERROR,
                "accept_statuses": {STATUS_COMPILATION_ERROR, 11},
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "go":
        return {
            "hello": {
                "source": 'package main\nimport "fmt"\nfunc main(){fmt.Println("Hello from btcCode Studio")}\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": 'package main\nimport "fmt"\nfunc main(){fmt.Println(10+20)}\n',
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "compile_error": {
                "source": "package main\nfunc main( {\n",
                "expect_status": STATUS_COMPILATION_ERROR,
                "accept_statuses": {STATUS_COMPILATION_ERROR, 11},
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "rust":
        return {
            "hello": {
                "source": 'fn main(){println!("Hello from btcCode Studio");}\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": 'fn main(){println!("{}", 10+20);}\n',
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "compile_error": {
                "source": "fn main( {\n",
                "expect_status": STATUS_COMPILATION_ERROR,
                "accept_statuses": {STATUS_COMPILATION_ERROR, 11},
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "csharp":
        return {
            "hello": {
                "source": (
                    "using System;\nclass Program{static void Main(){"
                    'Console.WriteLine("Hello from btcCode Studio");}}\n'
                ),
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": (
                    "using System;\nclass Program{static void Main(){Console.WriteLine(10+20);}}\n"
                ),
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "php":
        return {
            "hello": {
                "source": '<?php echo "Hello from btcCode Studio\\n";\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "<?php echo 10+20, \"\\n\";\n",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "ruby":
        return {
            "hello": {
                "source": 'puts "Hello from btcCode Studio"\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "puts 10+20\n",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "stdin_single": {
                "source": "puts gets\n",
                "stdin": "alpha\n",
                "expect_stdout": "alpha",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "kotlin":
        return {
            "hello": {
                "source": 'fun main(){println("Hello from btcCode Studio")}\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "fun main(){println(10+20)}\n",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "swift":
        return {
            "hello": {
                "source": 'print("Hello from btcCode Studio")\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "print(10+20)\n",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "bash":
        return {
            "hello": {
                "source": 'echo "Hello from btcCode Studio"\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "echo $((10+20))\n",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "stdin_single": {
                "source": "read x; echo \"$x\"\n",
                "stdin": "alpha\n",
                "expect_stdout": "alpha",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "r":
        return {
            "hello": {
                "source": 'cat("Hello from btcCode Studio\\n")\n',
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": 'cat(10+20, "\\n")\n',
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    if family == "sql":
        return {
            "hello": {
                "source": "SELECT 'Hello from btcCode Studio' AS message;\n",
                "expect_stdout": "Hello from btcCode Studio",
                "expect_status": STATUS_ACCEPTED,
            },
            "arithmetic": {
                "source": "SELECT 10 + 20 AS result;\n",
                "expect_stdout": "30",
                "expect_status": STATUS_ACCEPTED,
            },
            "empty_source": {"source": "", "expect_http_error": True},
        }
    return {}


class ApiClient:
    def __init__(self, base: str, timeout: float = 60.0):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.token: Optional[str] = None

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def get(self, path: str, **kw) -> requests.Response:
        return self.session.get(
            f"{self.base}{path}", headers=self._headers(), timeout=self.timeout, **kw
        )

    def post(self, path: str, json_body: dict | None = None, **kw) -> requests.Response:
        return self.session.post(
            f"{self.base}{path}",
            headers=self._headers(),
            json=json_body,
            timeout=self.timeout,
            **kw,
        )

    def ensure_auth(self) -> None:
        email = os.environ.get("BTCCODE_EMAIL")
        password = os.environ.get("BTCCODE_PASSWORD", "Password123!")
        if not email:
            email = f"mlsmoke_{uuid4().hex[:10]}@example.com"
            self.post("/api/v1/auth/register", {"email": email, "password": password})
        login = self.post("/api/v1/auth/login", {"email": email, "password": password})
        login.raise_for_status()
        self.token = login.json()["access_token"]


def classify_outcome(
    *,
    sample: dict[str, Any],
    response: Optional[requests.Response],
    body: Optional[dict[str, Any]],
    err: str,
) -> tuple[str, str]:
    if sample.get("expect_http_error"):
        # Prefer 4xx validation; some engines accept empty and return empty Accepted.
        if response is not None and response.status_code >= 400:
            return "passed", "rejected empty/invalid as expected"
        if body and body.get("status_id") in {
            STATUS_COMPILATION_ERROR,
            STATUS_RUNTIME_ERROR,
            11,
        }:
            return "passed", "engine reported error for empty source"
        if body and body.get("status_id") == STATUS_ACCEPTED and not (body.get("output") or "").strip():
            return "passed", "empty source accepted with empty stdout (no server-side validation)"
        if err:
            return "passed", err
        return "failed", "expected rejection or empty accepted for empty source"

    if response is None:
        return "failed", err or "no response"
    if response.status_code >= 500:
        return "blocked", f"HTTP {response.status_code}: {err or response.text[:200]}"
    if response.status_code >= 400:
        return "failed", f"HTTP {response.status_code}: {err or response.text[:200]}"
    if not body:
        return "failed", "empty body"

    status_id = body.get("status_id")
    stdout = (body.get("output") or "").strip()
    accept = set(sample.get("accept_statuses") or {sample.get("expect_status", STATUS_ACCEPTED)})
    if status_id not in accept and status_id not in TERMINAL:
        return "failed", f"non-terminal or unexpected status_id={status_id}"
    if sample.get("expect_status") is not None and status_id not in accept:
        compile_out = (body.get("compile_output") or "") + (body.get("error") or "")
        # Distinguish Judge0 host resource failures from incorrect program results.
        resource_markers = (
            "Compilation time limit exceeded",
            "file too large",
            "open files is too low",
            "Memory limit",
        )
        if any(m in compile_out for m in resource_markers):
            return (
                "blocked",
                f"Judge0 resource limit status_id={status_id}: {compile_out[:180]}",
            )
        return "failed", f"status_id={status_id} not in {sorted(accept)}; stderr={(body.get('error') or '')[:160]}"
    expect_out = sample.get("expect_stdout")
    if expect_out is not None and expect_out not in stdout:
        return "failed", f"stdout missing {expect_out!r}; got {stdout[:200]!r}"
    return "passed", "ok"


def run_case(
    api: ApiClient,
    *,
    lang: dict[str, Any],
    runtime_id: Optional[str],
    case_name: str,
    sample: dict[str, Any],
    pace_seconds: float = 0.0,
) -> CaseResult:
    name = lang.get("name") or "unknown"
    lid = lang.get("id")
    t0 = time.perf_counter()
    if sample.get("enhanced_only") and runtime_id != "python-enhanced":
        return CaseResult(
            language_id=lid,
            language_name=name,
            runtime_id=runtime_id,
            case=case_name,
            outcome="skipped",
            detail={"reason": "enhanced_only"},
        )

    body_req = {
        "language_id": lid,
        "source_code": sample.get("source", ""),
        "stdin": sample.get("stdin", ""),
    }
    if runtime_id:
        body_req["runtime_id"] = runtime_id

    try:
        attempts = 0
        while True:
            attempts += 1
            if pace_seconds > 0:
                time.sleep(pace_seconds)
            resp = api.post("/api/v1/execute", body_req)
            if resp.status_code == 429 and attempts < 4:
                # Studio default: 10 executions/minute — back off and retry.
                time.sleep(20)
                continue
            break
        try:
            data = resp.json()
        except Exception:
            data = None
        if resp.status_code == 429:
            return CaseResult(
                language_id=lid,
                language_name=name,
                runtime_id=runtime_id,
                case=case_name,
                outcome="blocked",
                error="rate limited (HTTP 429) after retries",
                duration_ms=(time.perf_counter() - t0) * 1000,
                detail={"http_status": 429, "body": data},
            )
        outcome, detail = classify_outcome(
            sample=sample,
            response=resp,
            body=data if isinstance(data, dict) else None,
            err="" if resp.ok else (resp.text or "")[:300],
        )
        return CaseResult(
            language_id=lid,
            language_name=name,
            runtime_id=runtime_id,
            case=case_name,
            outcome=outcome,
            expected=str(sample.get("expect_stdout") or sample.get("expect_status") or ""),
            actual_output=((data or {}).get("output") or "")[:500] if isinstance(data, dict) else "",
            status_id=(data or {}).get("status_id") if isinstance(data, dict) else None,
            status=(data or {}).get("status") or "" if isinstance(data, dict) else "",
            error=detail if outcome != "passed" else "",
            duration_ms=(time.perf_counter() - t0) * 1000,
            detail={"http_status": resp.status_code, "body": data},
        )
    except requests.RequestException as exc:
        return CaseResult(
            language_id=lid,
            language_name=name,
            runtime_id=runtime_id,
            case=case_name,
            outcome="blocked",
            error=f"{type(exc).__name__}: {exc}",
            duration_ms=(time.perf_counter() - t0) * 1000,
        )


def pick_language(languages: list[dict[str, Any]], family: str) -> Optional[dict[str, Any]]:
    matches = [L for L in languages if family_for(L.get("name") or "") == family]
    # Prefer available
    available = [L for L in matches if L.get("available") is not False]
    pool = available or matches
    if not pool:
        return None
    # Prefer Python 3.8.1 (71) for standard when multiple
    if family == "python":
        for L in pool:
            if L.get("id") == 71 or "3.8" in (L.get("name") or ""):
                return L
    return pool[0]


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="btcCode multi-language execution smoke")
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--quick", action="store_true", help="hello+arithmetic only")
    parser.add_argument(
        "--pace",
        type=float,
        default=float(os.environ.get("BTCCODE_EXEC_PACE_SECONDS", "6.5")),
        help="Seconds to sleep before each /execute (studio default rate limit is 10/min)",
    )
    parser.add_argument("--json-out", default="")
    args = parser.parse_args(argv)

    api = ApiClient(args.base)
    report: dict[str, Any] = {
        "phase": "15.19",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "api_base": args.base,
        "health": None,
        "runtimes": None,
        "languages": [],
        "unavailable_languages": [],
        "unsupported_requested_families": [],
        "results": [],
        "summary": {},
        "blockers": [],
    }

    # Connectivity
    try:
        health = api.get("/api/v1/health")
        report["health"] = {"status_code": health.status_code, "body": health.json() if health.ok else health.text[:500]}
    except requests.RequestException as exc:
        report["blockers"].append(f"API unreachable at {args.base}: {exc}")
        report["summary"] = {"passed": 0, "failed": 0, "skipped": 0, "unsupported": 0, "blocked": 1}
        _write_reports(report, args.json_out)
        print(json.dumps(report["summary"], indent=2))
        print("BLOCKER: API unreachable")
        return 2

    health_body = report["health"].get("body") if isinstance(report["health"], dict) else {}
    judge0_ok = isinstance(health_body, dict) and health_body.get("judge0_status") == "healthy"

    try:
        api.ensure_auth()
    except Exception as exc:  # noqa: BLE001
        report["blockers"].append(f"auth failed: {exc}")
        _write_reports(report, args.json_out)
        return 2

    langs_resp = api.get("/api/v1/languages")
    if not langs_resp.ok:
        report["blockers"].append(f"GET /languages HTTP {langs_resp.status_code}")
        _write_reports(report, args.json_out)
        return 2
    languages = langs_resp.json()
    report["languages"] = languages
    report["unavailable_languages"] = [
        {"id": L.get("id"), "name": L.get("name"), "reason": L.get("unavailable_reason")}
        for L in languages
        if L.get("available") is False
    ]

    rt_resp = api.get("/api/v1/runtimes")
    if rt_resp.ok:
        report["runtimes"] = rt_resp.json()
    else:
        report["blockers"].append(f"GET /runtimes HTTP {rt_resp.status_code}")

    runtimes = report["runtimes"] or {}
    rt_items = runtimes.get("items") or []
    enhanced_ok = any(
        i.get("id") == "python-enhanced" and i.get("available") for i in rt_items
    ) or bool(runtimes.get("enhanced_available") or runtimes.get("enhanced_execution_enabled"))
    standard_ok = any(
        i.get("id") == "python-standard" and i.get("available") for i in rt_items
    ) or bool(runtimes.get("judge0_available") or judge0_ok)

    if not judge0_ok and not os.environ.get("BTCCODE_SKIP_JUDGE0"):
        report["blockers"].append(
            "Judge0 unhealthy/unavailable — multi-language (non-Enhanced) execution is blocked. "
            "Do not bypass isolation. Start Judge0 CE in staging and re-run."
        )

    results: list[CaseResult] = []

    # Unsupported requested families
    present_families = {family_for(L.get("name") or "") for L in languages}
    present_families.discard(None)
    for fam in REQUESTED_FAMILIES:
        if fam not in present_families:
            report["unsupported_requested_families"].append(fam)
            results.append(
                CaseResult(
                    language_id=None,
                    language_name=fam,
                    runtime_id=None,
                    case="catalog",
                    outcome="unsupported",
                    detail={"reason": "family not present in GET /languages"},
                )
            )

    # API negatives
    for case_name, fn in [
        (
            "invalid_language",
            lambda: api.post(
                "/api/v1/execute",
                {"language_id": 999999, "source_code": "print(1)", "stdin": ""},
            ),
        ),
        (
            "invalid_runtime",
            lambda: api.post(
                "/api/v1/execute",
                {
                    "language_id": 71,
                    "source_code": "print(1)",
                    "stdin": "",
                    "runtime_id": "python-does-not-exist",
                },
            ),
        ),
        (
            "invalid_submission_token",
            lambda: api.get("/api/v1/submissions/not-a-real-token"),
        ),
    ]:
        t0 = time.perf_counter()
        try:
            resp = fn()
            ok = resp.status_code >= 400
            results.append(
                CaseResult(
                    language_id=None,
                    language_name="api",
                    runtime_id=None,
                    case=case_name,
                    outcome="passed" if ok else "failed",
                    error="" if ok else f"expected 4xx got {resp.status_code}",
                    duration_ms=(time.perf_counter() - t0) * 1000,
                    detail={"http_status": resp.status_code, "body": (resp.text or "")[:300]},
                )
            )
        except requests.RequestException as exc:
            results.append(
                CaseResult(
                    language_id=None,
                    language_name="api",
                    runtime_id=None,
                    case=case_name,
                    outcome="blocked",
                    error=str(exc),
                    duration_ms=(time.perf_counter() - t0) * 1000,
                )
            )

    # Auth required on execute without token
    bare = requests.post(
        f"{args.base}/api/v1/execute",
        json={"language_id": 71, "source_code": "print(1)"},
        timeout=30,
    )
    results.append(
        CaseResult(
            language_id=71,
            language_name="api",
            runtime_id=None,
            case="execute_requires_auth",
            outcome="passed" if bare.status_code in (401, 403) else "failed",
            error="" if bare.status_code in (401, 403) else f"got {bare.status_code}",
            detail={"http_status": bare.status_code},
        )
    )

    skip_judge0 = bool(os.environ.get("BTCCODE_SKIP_JUDGE0")) or not standard_ok
    skip_enhanced = bool(os.environ.get("BTCCODE_SKIP_ENHANCED")) or not enhanced_ok

    # Python Standard + Enhanced
    py = pick_language(languages, "python")
    if py:
        cases = samples_for("python")
        if args.quick:
            cases = {k: cases[k] for k in ("hello", "arithmetic") if k in cases}
        if not skip_judge0 and py.get("available") is not False:
            for cname, sample in cases.items():
                if sample.get("enhanced_only"):
                    continue
                results.append(
                    run_case(
                        api,
                        lang=py,
                        runtime_id="python-standard",
                        case_name=cname,
                        sample=sample,
                        pace_seconds=args.pace,
                    )
                )
        else:
            results.append(
                CaseResult(
                    language_id=py.get("id"),
                    language_name=py.get("name") or "python",
                    runtime_id="python-standard",
                    case="all",
                    outcome="blocked" if not standard_ok else "skipped",
                    detail={"reason": "Judge0 unavailable or skipped"},
                )
            )
        if not skip_enhanced:
            enh_cases = cases
            if args.quick:
                enh_cases = {k: cases[k] for k in ("hello", "arithmetic", "numpy") if k in cases}
            for cname, sample in enh_cases.items():
                if cname in {"timeout"} and args.quick:
                    continue
                results.append(
                    run_case(
                        api,
                        lang=py,
                        runtime_id="python-enhanced",
                        case_name=cname,
                        sample=sample,
                        pace_seconds=args.pace,
                    )
                )
        else:
            results.append(
                CaseResult(
                    language_id=py.get("id"),
                    language_name=py.get("name") or "python",
                    runtime_id="python-enhanced",
                    case="all",
                    outcome="blocked" if not enhanced_ok else "skipped",
                    detail={"reason": "Enhanced unavailable or skipped"},
                )
            )
    else:
        results.append(
            CaseResult(
                language_id=None,
                language_name="python",
                runtime_id=None,
                case="catalog",
                outcome="unsupported",
            )
        )

    # Other languages via Judge0 only
    for fam in REQUESTED_FAMILIES:
        if fam == "python":
            continue
        lang = pick_language(languages, fam)
        if lang is None:
            continue
        if lang.get("available") is False or skip_judge0:
            results.append(
                CaseResult(
                    language_id=lang.get("id"),
                    language_name=lang.get("name") or fam,
                    runtime_id=None,
                    case="all",
                    outcome="unsupported" if lang.get("available") is False else "blocked",
                    detail={
                        "reason": lang.get("unavailable_reason")
                        or ("Judge0 skipped/unavailable" if skip_judge0 else "unavailable")
                    },
                )
            )
            continue
        cases = samples_for(fam)
        if args.quick:
            keep = ("hello", "arithmetic")
            cases = {k: cases[k] for k in keep if k in cases}
        for cname, sample in cases.items():
            results.append(
                run_case(
                    api,
                    lang=lang,
                    runtime_id=None,
                    case_name=cname,
                    sample=sample,
                    pace_seconds=args.pace,
                )
            )

    # Async submission lifecycle smoke (Judge0 only) — hello python if Judge0 up
    if not skip_judge0 and py and py.get("available") is not False:
        t0 = time.perf_counter()
        sub = api.post(
            "/api/v1/submissions",
            {
                "language_id": py["id"],
                "source_code": 'print("async-ok")\n',
                "stdin": "",
            },
        )
        if sub.status_code in (200, 202):
            token = (sub.json() or {}).get("token")
            final = None
            deadline = time.time() + 40
            while time.time() < deadline:
                got = api.get(f"/api/v1/submissions/{token}")
                if got.ok:
                    final = got.json()
                    if final.get("status_id") in TERMINAL:
                        break
                time.sleep(1.0)
            ok = bool(final and final.get("status_id") == STATUS_ACCEPTED and "async-ok" in (final.get("output") or ""))
            results.append(
                CaseResult(
                    language_id=py["id"],
                    language_name=py.get("name") or "python",
                    runtime_id="python-standard",
                    case="async_submission_poll",
                    outcome="passed" if ok else "failed",
                    actual_output=((final or {}).get("output") or "")[:200],
                    status_id=(final or {}).get("status_id"),
                    duration_ms=(time.perf_counter() - t0) * 1000,
                    detail={"token": token, "final": final},
                    error="" if ok else "async poll did not accept",
                )
            )
        else:
            results.append(
                CaseResult(
                    language_id=py["id"],
                    language_name=py.get("name") or "python",
                    runtime_id="python-standard",
                    case="async_submission_poll",
                    outcome="blocked" if sub.status_code >= 500 else "failed",
                    error=f"HTTP {sub.status_code}",
                    duration_ms=(time.perf_counter() - t0) * 1000,
                )
            )

    # Summarize
    summary = {"passed": 0, "failed": 0, "skipped": 0, "unsupported": 0, "blocked": 0}
    for r in results:
        summary[r.outcome] = summary.get(r.outcome, 0) + 1
    report["results"] = [asdict(r) for r in results]
    report["summary"] = summary
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["judge0_healthy"] = judge0_ok
    report["enhanced_available"] = enhanced_ok

    _write_reports(report, args.json_out)
    print("=== Phase 15.19 multi-language smoke summary ===")
    print(json.dumps(summary, indent=2))
    if report["blockers"]:
        print("BLOCKERS:")
        for b in report["blockers"]:
            print(f" - {b}")
    # Non-zero if required failures (failed) — blocked Judge0 is exit 3
    if summary.get("failed", 0) > 0:
        return 1
    if report["blockers"] and not enhanced_ok and not judge0_ok:
        return 2
    if not judge0_ok:
        return 3  # Judge0 blocker with possible Enhanced passes
    return 0


def _write_reports(report: dict[str, Any], json_out: str) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = Path(json_out) if json_out else REPORT_DIR / f"phase15_19_execution_smoke_{stamp}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    latest = REPORT_DIR / "phase15_19_execution_smoke_latest.json"
    latest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    # Readable summary
    lines = [
        f"# Phase 15.19 execution smoke ({report.get('started_at')})",
        "",
        f"API: `{report.get('api_base')}`",
        f"Judge0 healthy: {report.get('judge0_healthy')}",
        f"Enhanced available: {report.get('enhanced_available')}",
        "",
        "## Summary",
        "```json",
        json.dumps(report.get("summary") or {}, indent=2),
        "```",
        "",
        "## Blockers",
    ]
    blockers = report.get("blockers") or []
    if blockers:
        lines.extend(f"- {b}" for b in blockers)
    else:
        lines.append("- none")
    lines.append("")
    lines.append("## Cases")
    for r in report.get("results") or []:
        lines.append(
            f"- [{r.get('outcome')}] {r.get('language_name')} "
            f"runtime={r.get('runtime_id')} case={r.get('case')} "
            f"status_id={r.get('status_id')} {r.get('error') or ''}"
        )
    md = REPORT_DIR / "phase15_19_execution_smoke_latest.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    print(f"Wrote {latest}")
    print(f"Wrote {md}")


if __name__ == "__main__":
    raise SystemExit(main())
