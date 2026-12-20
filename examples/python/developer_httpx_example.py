"""httpx example for the developer Compiler API (no SDK required)."""

from __future__ import annotations

import os
import sys
import time

import httpx

BASE = os.environ.get("BTCCODE_API_BASE", "http://127.0.0.1:8080").rstrip("/")
KEY = os.environ.get("BTCCODE_API_KEY")
if not KEY:
    raise SystemExit("Set BTCCODE_API_KEY")


def main() -> None:
    headers = {"X-API-Key": KEY, "Accept": "application/json"}
    with httpx.Client(base_url=BASE, headers=headers, timeout=120.0) as client:
        langs = client.get("/api/v1/developer/languages")
        langs.raise_for_status()
        print("languages", len(langs.json()))

        runtimes = client.get("/api/v1/developer/runtimes")
        runtimes.raise_for_status()
        print("runtimes", [r["id"] for r in runtimes.json().get("items", [])])

        sync = client.post(
            "/api/v1/developer/execute",
            json={
                "language_id": 71,
                "source_code": "print('httpx-ok')\nprint(10+20)\n",
                "runtime_id": "python-standard",
            },
        )
        if sync.status_code == 429:
            print("rate limited; retry later")
            sys.exit(1)
        sync.raise_for_status()
        print("sync", sync.json()["status"], repr(sync.json().get("output")))

        submitted = client.post(
            "/api/v1/developer/submissions",
            json={"language_id": 71, "source_code": "print('async')\n"},
        )
        submitted.raise_for_status()
        sid = submitted.json()["id"]
        for _ in range(30):
            result = client.get(f"/api/v1/developer/submissions/{sid}")
            result.raise_for_status()
            body = result.json()
            if body.get("status_id") in {3, 4, 5, 6, 7, 8, 11, 12}:
                print("async", body["status"], repr(body.get("output")))
                break
            time.sleep(1)

        print("usage", client.get("/api/v1/developer/usage").json()["daily"])


if __name__ == "__main__":
    main()
