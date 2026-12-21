"""Probe authenticated LSP completions against a running gateway."""
from __future__ import annotations

import asyncio
import json
import sys
import time
from uuid import uuid4

import requests
import websockets

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
WS_BASE = BASE.replace("http://", "ws://").replace("https://", "wss://")


def _complete_sync(ws_uri: str, root_uri: str, document_uri: str, source: str, needles: tuple[str, ...]) -> dict:
    return asyncio.run(_complete(ws_uri, root_uri, document_uri, source, needles))


async def _complete(ws_uri: str, root_uri: str, document_uri: str, source: str, needles: tuple[str, ...]) -> dict:
    async with websockets.connect(ws_uri, open_timeout=30, max_size=8_000_000) as ws:
        session = json.loads(await asyncio.wait_for(ws.recv(), timeout=60))
        params = session.get("params") or {}
        root_uri = params.get("rootUri") or root_uri
        document_uri = params.get("documentUri") or document_uri
        await ws.send(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "processId": None,
                        "rootUri": root_uri,
                        "capabilities": {
                            "textDocument": {"completion": {"contextSupport": True}}
                        },
                    },
                }
            )
        )
        while True:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
            if msg.get("id") == 1 and "result" in msg:
                break
        await ws.send(json.dumps({"jsonrpc": "2.0", "method": "initialized", "params": {}}))
        await ws.send(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "textDocument/didOpen",
                    "params": {
                        "textDocument": {
                            "uri": document_uri,
                            "languageId": "python",
                            "version": 1,
                            "text": source,
                        }
                    },
                }
            )
        )
        await asyncio.sleep(2)
        line = source.strip().splitlines()[-1]
        await ws.send(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "textDocument/completion",
                    "params": {
                        "textDocument": {"uri": document_uri},
                        "position": {"line": 1, "character": len(line)},
                        "context": {"triggerKind": 2, "triggerCharacter": "."},
                    },
                }
            )
        )
        t0 = time.time()
        labels: list[str] = []
        while time.time() - t0 < 20:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=20))
            if msg.get("id") == 2:
                result = msg.get("result")
                items = (
                    result
                    if isinstance(result, list)
                    else (result or {}).get("items") or []
                )
                labels = [str(i.get("label")) for i in items]
                break
        hit = [n for n in needles if n in labels]
        return {
            "rootUri": root_uri,
            "documentUri": document_uri,
            "extraPaths": params.get("extraPaths"),
            "count": len(labels),
            "hits": hit,
            "sample": labels[:12],
        }


def main() -> int:
    email = f"ischeck_{uuid4().hex[:10]}@example.com"
    password = "Password123!"
    requests.post(f"{BASE}/api/v1/auth/register", json={"email": email, "password": password}, timeout=30)
    token = requests.post(
        f"{BASE}/api/v1/auth/login", json={"email": email, "password": password}, timeout=30
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    project = requests.post(
        f"{BASE}/api/v1/projects",
        headers=headers,
        json={"name": f"IS Check {uuid4().hex[:6]}", "python_version": "3.11.11"},
        timeout=60,
    ).json()
    out = {"email": email, "project_id": project.get("id"), "checks": {}}
    cases = [
        ("math", "import math\nx = math.\n", ("sqrt", "sin", "cos")),
        ("numpy", "import numpy as np\nx = np.\n", ("mean", "array", "zeros")),
        ("pandas", "import pandas as pd\nx = pd.\n", ("DataFrame", "read_csv")),
        ("sklearn", "from sklearn import linear_model\nx = linear_model.\n", ("LinearRegression",)),
    ]
    for name, source, needles in cases:
        ticket = requests.post(
            f"{BASE}/api/v1/lsp/ticket",
            headers=headers,
            json={"project_id": project["id"]},
            timeout=120,
        ).json()
        ws_uri = f"{WS_BASE}/api/v1/lsp/ws?ticket={ticket['ticket']}"
        try:
            result = _complete_sync(ws_uri, "", "", source, needles)
            result["ok"] = bool(result["hits"])
        except Exception as exc:
            result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        out["checks"][name] = result
    print(json.dumps(out, indent=2))
    failed = [k for k, v in out["checks"].items() if not v.get("ok")]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
