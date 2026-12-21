"""
btcCode Studio Locust scenarios (Phase 15.22).

Safety defaults:
  - Requires BTCCODE_API_KEY
  - Execute tasks gated by LOCUST_ENABLE_EXECUTE (default true but respect LOCUST_MAX_SUBMISSIONS)
  - Multilang / Enhanced / IntelliSense off unless explicitly enabled
  - Progressive stages >10 users need LOCUST_APPROVE_STAGE

Usage:
  pip install -r loadtests/requirements.txt
  set BTCCODE_API_KEY=...
  set BTCCODE_BASE_URL=http://127.0.0.1:8000
  locust -f loadtests/locustfile.py --host %BTCCODE_BASE_URL% --users 1 --spawn-rate 1 --run-time 30s --headless

Or: python loadtests/run_progressive.py --max-stage 1
"""

from __future__ import annotations

import itertools
import os
import sys
import threading
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from locust import HttpUser, between, events, task
from locust.env import Environment

from loadtests.abort import bind_abort
from loadtests.config import load_config
from loadtests.payloads import execute_body
from loadtests.report import collect_stats, git_commit, write_reports

_CFG = load_config()
_SUBMIT_LOCK = threading.Lock()
_SUBMIT_COUNT = 0
_REPO = str(_ROOT)


def _can_submit() -> bool:
    global _SUBMIT_COUNT
    with _SUBMIT_LOCK:
        if _SUBMIT_COUNT >= _CFG.max_submissions:
            return False
        _SUBMIT_COUNT += 1
        return True


@events.init.add_listener
def on_locust_init(environment: Environment, **kwargs):
    bind_abort(environment, _CFG)


@events.quitting.add_listener
def on_quitting(environment: Environment, **kwargs):
    meta = {
        "base_url": _CFG.base_url,
        "users": getattr(environment.runner, "target_user_count", None),
        "git_commit": git_commit(__import__("pathlib").Path(_REPO)),
        "enable_execute": _CFG.enable_execute,
        "enable_enhanced": _CFG.enable_enhanced,
        "enable_multilang": _CFG.enable_multilang,
        "max_submissions": _CFG.max_submissions,
        "submissions_attempted": _SUBMIT_COUNT,
        "api_key_present": bool(_CFG.api_key),
        # never include the key
    }
    data = collect_stats(environment, meta)
    out = __import__("pathlib").Path(_REPO) / "reports" / "loadtests"
    paths = write_reports(data, out, prefix="locust")
    print("Wrote reports:", {k: str(v) for k, v in paths.items()})


class DeveloperApiUser(HttpUser):
    """Mixed developer API workload (default Locust user class)."""

    wait_time = between(_CFG.wait_min, _CFG.wait_max)
    host = _CFG.base_url

    def on_start(self):
        if not _CFG.api_key:
            raise RuntimeError("BTCCODE_API_KEY required for load tests")
        self.headers = {"X-API-Key": _CFG.api_key, "Accept": "application/json"}
        self._lang_cycle = itertools.cycle(
            ["javascript", "c", "cpp", "java", "go", "php", "ruby"]
        )

    @task(5)
    def health(self):
        self.client.get("/api/v1/health", name="GET /health")

    @task(4)
    def languages(self):
        self.client.get(
            "/api/v1/developer/languages",
            headers=self.headers,
            name="GET /developer/languages",
        )

    @task(3)
    def runtimes(self):
        self.client.get(
            "/api/v1/developer/runtimes",
            headers=self.headers,
            name="GET /developer/runtimes",
        )

    @task(2)
    def usage(self):
        self.client.get(
            "/api/v1/developer/usage",
            headers=self.headers,
            name="GET /developer/usage",
        )

    @task(2)
    def packages_search(self):
        self.client.get(
            "/api/v1/packages/search",
            headers=self.headers,
            params={"q": "numpy"},
            name="GET /packages/search",
        )

    @task(1)
    def execute_standard_python(self):
        if not _CFG.enable_execute or not _can_submit():
            return
        body = execute_body("python")
        with self.client.post(
            "/api/v1/developer/execute",
            headers=self.headers,
            json=body,
            name="POST /developer/execute python",
            catch_response=True,
        ) as resp:
            if resp.status_code == 429:
                resp.failure("rate_limited")
            elif resp.status_code >= 400:
                resp.failure(f"http_{resp.status_code}")
            else:
                resp.success()

    @task(1)
    def execute_enhanced(self):
        if not _CFG.enable_execute or not _CFG.enable_enhanced or not _can_submit():
            return
        body = execute_body("python_enhanced")
        self.client.post(
            "/api/v1/developer/execute",
            headers=self.headers,
            json=body,
            name="POST /developer/execute enhanced",
        )

    @task(1)
    def execute_multilang(self):
        if not _CFG.enable_execute or not _CFG.enable_multilang or not _can_submit():
            return
        lang = next(self._lang_cycle)
        body = execute_body(lang)
        with self.client.post(
            "/api/v1/developer/execute",
            headers=self.headers,
            json=body,
            name=f"POST /developer/execute {lang}",
            catch_response=True,
        ) as resp:
            if resp.status_code == 503:
                # Engine unavailable — count as failure; report as blocker later
                resp.failure("engine_unavailable")
            elif resp.status_code >= 400:
                resp.failure(f"http_{resp.status_code}")
            else:
                resp.success()

    @task(1)
    def async_submit_and_poll(self):
        if not _CFG.enable_execute or not _can_submit():
            return
        body = execute_body("python")
        with self.client.post(
            "/api/v1/developer/submissions",
            headers=self.headers,
            json=body,
            name="POST /developer/submissions",
            catch_response=True,
        ) as created:
            if created.status_code not in (200, 202):
                created.failure(f"http_{created.status_code}")
                return
            created.success()
            try:
                sid = created.json().get("id")
            except Exception:
                return
        if not sid:
            return
        self.client.get(
            f"/api/v1/developer/submissions/{sid}",
            headers=self.headers,
            name="GET /developer/submissions/:id",
        )


class AuthBaselineUser(HttpUser):
    """Login + JWT paths when BTCCODE_JWT or login creds provided. Weight via --class."""

    wait_time = between(1, 2)
    host = _CFG.base_url

    def on_start(self):
        self.token = _CFG.jwt_token
        self.headers = {}
        if self.token:
            self.headers = {"Authorization": f"Bearer {self.token}"}

    @task(3)
    def health_live(self):
        self.client.get("/api/v1/health/live", name="GET /health/live")

    @task(1)
    def dashboard_proxy(self):
        # Prefer authenticated package search if JWT present; else health only
        if self.headers:
            self.client.get(
                "/api/v1/packages/search",
                headers=self.headers,
                params={"q": "pandas"},
                name="GET /packages/search jwt",
            )


class IntelliSenseUser(HttpUser):
    """REST IntelliSense load — disabled unless LOCUST_ENABLE_INTELLISENSE=1."""

    wait_time = between(0.5, 1.5)
    host = _CFG.base_url

    def on_start(self):
        if not _CFG.enable_intellisense:
            # Locust still may spawn; make tasks no-op
            self.headers = {}
            return
        key = _CFG.api_key
        if not key:
            raise RuntimeError("BTCCODE_API_KEY required for IntelliSense load")
        self.headers = {"X-API-Key": key, "Content-Type": "application/json"}
        # Create a disposable project for completions
        with self.client.post(
            "/api/v1/projects",
            headers=self.headers,
            json={"name": "loadtest-intellisense"},
            name="POST /projects",
            catch_response=True,
        ) as resp:
            if resp.status_code >= 400:
                self.project_id: Optional[int] = None
                resp.failure(f"http_{resp.status_code}")
            else:
                self.project_id = resp.json().get("id")
                resp.success()

    @task(3)
    def completions(self):
        if not _CFG.enable_intellisense or not getattr(self, "project_id", None):
            return
        self.client.post(
            "/api/v1/intellisense/completions",
            headers=self.headers,
            json={
                "project_id": self.project_id,
                "source_code": "import math\nmath.",
                "line": 1,
                "character": 5,
            },
            name="POST /intellisense/completions",
        )

    @task(1)
    def hover(self):
        if not _CFG.enable_intellisense or not getattr(self, "project_id", None):
            return
        self.client.post(
            "/api/v1/intellisense/hover",
            headers=self.headers,
            json={
                "project_id": self.project_id,
                "source_code": "import math\nmath.pi",
                "line": 1,
                "character": 5,
            },
            name="POST /intellisense/hover",
        )

    def on_stop(self):
        pid = getattr(self, "project_id", None)
        if pid and _CFG.enable_intellisense:
            self.client.delete(
                f"/api/v1/projects/{pid}",
                headers=self.headers,
                name="DELETE /projects/:id",
            )


# Default shape for headless runs: DeveloperApiUser only.
# Example: locust -f loadtests/locustfile.py DeveloperApiUser
