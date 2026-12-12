"""
Baseline Locust scenarios for btcCode Studio (localhost only).

Usage (operator-controlled; do not auto-run high concurrency):

  pip install locust
  set BTCCODE_API_KEY=...
  locust -f loadtests/locustfile.py --host http://127.0.0.1:8000 --users 5 --spawn-rate 1 --run-time 2m --headless

Safety: keep users <= 10 unless infrastructure is approved. Stop if error rate > 5% or p95 > 5s.
"""

from __future__ import annotations

import os

from locust import HttpUser, between, task


class DeveloperApiUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        self.api_key = os.environ.get("BTCCODE_API_KEY", "")
        if not self.api_key:
            raise RuntimeError("BTCCODE_API_KEY required for load tests")
        self.headers = {"X-API-Key": self.api_key}

    @task(5)
    def health(self):
        self.client.get("/api/v1/health")

    @task(3)
    def languages(self):
        self.client.get("/api/v1/developer/languages", headers=self.headers)

    @task(2)
    def usage(self):
        self.client.get("/api/v1/developer/usage", headers=self.headers)

    @task(1)
    def execute_python(self):
        self.client.post(
            "/api/v1/developer/execute",
            headers=self.headers,
            json={"language_id": 71, "source_code": "print(1)", "stdin": ""},
        )

    @task(1)
    def search_packages(self):
        self.client.get("/api/v1/packages/search", headers=self.headers, params={"q": "numpy"})
