#!/usr/bin/env python3
"""
btcCode Studio — external sample client backend.

Stores the private API key server-side and proxies approved developer routes.
The browser never receives BTCCODE_API_KEY.

  set BTCCODE_API_KEY=btc_live_...
  set BTCCODE_API_BASE=http://127.0.0.1:8080
  python examples/external-client/server.py
  open http://127.0.0.1:8791
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

API_KEY = os.environ.get("BTCCODE_API_KEY", "").strip()
API_BASE = os.environ.get("BTCCODE_API_BASE", "http://127.0.0.1:8080").rstrip("/")
PORT = int(os.environ.get("PORT", "8791"))
STATIC_DIR = Path(__file__).resolve().parent / "static"

ALLOW_PREFIXES = (
    "/api/v1/developer/",
    "/api/v1/packages/",
    "/api/v1/projects",
    "/api/v1/package-jobs/",
)


def upstream(path_qs: str, method: str, body: bytes | None, content_type: str | None) -> tuple[int, bytes, str]:
    url = f"{API_BASE}{path_qs}"
    headers = {
        "Accept": "application/json",
        "X-API-Key": API_KEY,
    }
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=body if method != "GET" else None, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, resp.read(), resp.headers.get("Content-Type", "application/json")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers.get("Content-Type", "application/json")
    except urllib.error.URLError as exc:
        payload = json.dumps({"detail": f"Upstream unreachable: {exc.reason}"}).encode()
        return 502, payload, "application/json"


class Handler(BaseHTTPRequestHandler):
    server_version = "btcCodeExternalClient/1.0"

    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send(204, b"", "text/plain")

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            html = (STATIC_DIR / "index.html").read_bytes()
            self._send(200, html, "text/html; charset=utf-8")
            return
        if parsed.path == "/health":
            self._send(200, json.dumps({"ok": True, "upstream": API_BASE}).encode(), "application/json")
            return
        if parsed.path.startswith("/api/"):
            self._proxy("GET", b"")
            return
        self._send(404, b'{"detail":"not found"}', "application/json")

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else b""
        parsed = urlparse(self.path)
        if parsed.path == "/proxy/execute":
            try:
                payload: dict[str, Any] = json.loads(body.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                self._send(400, b'{"detail":"invalid json"}', "application/json")
                return
            upstream_body = json.dumps(
                {
                    "language_id": int(payload["language_id"]),
                    "source_code": payload.get("source_code") or "",
                    "stdin": payload.get("stdin") or "",
                    "runtime_id": payload.get("runtime_id") or None,
                }
            ).encode()
            # strip null runtime
            data = json.loads(upstream_body)
            if not data.get("runtime_id"):
                data.pop("runtime_id", None)
            upstream_body = json.dumps(data).encode()
            code, resp, ctype = upstream(
                "/api/v1/developer/execute",
                "POST",
                upstream_body,
                "application/json",
            )
            self._send(code, resp, ctype)
            return
        if parsed.path.startswith("/api/"):
            self._proxy("POST", body)
            return
        self._send(404, b'{"detail":"not found"}', "application/json")

    def _proxy(self, method: str, body: bytes) -> None:
        parsed = urlparse(self.path)
        if not any(parsed.path == p or parsed.path.startswith(p) for p in ALLOW_PREFIXES):
            self._send(404, b'{"detail":"route not allowed by proxy policy"}', "application/json")
            return
        path_qs = parsed.path
        if parsed.query:
            path_qs = f"{parsed.path}?{parsed.query}"
        code, resp, ctype = upstream(
            path_qs,
            method,
            body if method != "GET" else None,
            self.headers.get("Content-Type"),
        )
        self._send(code, resp, ctype)

    def log_message(self, fmt: str, *args) -> None:
        # Never log Authorization / API keys (none are accepted from browser).
        sys_stderr_write = getattr(self, "wfile", None)
        print("%s - %s" % (self.address_string(), fmt % args))


def main() -> int:
    if not API_KEY:
        print("ERROR: set BTCCODE_API_KEY (never commit secrets).")
        return 1
    if not STATIC_DIR.exists():
        print(f"ERROR: missing static dir {STATIC_DIR}")
        return 1
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"External client listening on http://127.0.0.1:{PORT}")
    print(f"Upstream API: {API_BASE}")
    print("API key is kept server-side only.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
