"""A/B diagnostics: direct Pyright stdio vs authenticated FastAPI WebSocket gateway."""

from __future__ import annotations

import json
import subprocess
import threading
import time
from pathlib import Path
from queue import Empty, Queue
from uuid import uuid4

import pytest
import requests
from fastapi.testclient import TestClient

from app.main import app
from app.services import lsp_service
from scripts.seed_package_catalogue import main as seed_catalogue

http = TestClient(app)
SOURCE = "import math\nx = math.\n"


def setup_module():
    seed_catalogue()


def _auth_headers_via(base: str | None = None):
    """Register/login; when base is set, use HTTP against a live server."""
    email = f"wslsp_{uuid4().hex[:10]}@example.com"
    payload = {"email": email, "password": "Password123!"}
    if base:
        requests.post(f"{base}/api/v1/auth/register", json=payload, timeout=30)
        token = requests.post(
            f"{base}/api/v1/auth/login", json=payload, timeout=30
        ).json()["access_token"]
    else:
        http.post("/api/v1/auth/register", json=payload)
        token = http.post("/api/v1/auth/login", json=payload).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _assert_tenant_workspace_uris(root_uri: str, document_uri: str) -> None:
    assert "analysis-runtime" not in root_uri
    assert "lsp-workspaces" in root_uri or "project_" in root_uri
    assert "main.py" in document_uri
    assert document_uri.startswith(root_uri.rstrip("/"))


def _pyright_or_skip():
    if not lsp_service._pyright_available():
        pytest.skip("pyright-langserver not installed")
    return lsp_service._pyright_cmd()


def _read_loop(stdout, q: Queue) -> None:
    buf = bytearray()
    while True:
        chunk = stdout.read(4096)
        if not chunk:
            q.put(None)
            return
        buf.extend(chunk)
        while True:
            he = buf.find(b"\r\n\r\n")
            if he == -1:
                break
            header = bytes(buf[:he]).decode("ascii", errors="ignore")
            length = 0
            for line in header.split("\r\n"):
                if line.lower().startswith("content-length:"):
                    length = int(line.split(":", 1)[1].strip())
            bs = he + 4
            if len(buf) < bs + length:
                break
            body = bytes(buf[bs : bs + length])
            del buf[: bs + length]
            q.put(json.loads(body.decode("utf-8")))


def test_a_direct_pyright_math_completion(tmp_path: Path):
    """Standalone stdio protocol — must match EC2 diagnostic (sqrt/sin/cos)."""
    cmd = _pyright_or_skip()
    lsp_service.ensure_workspace_config(
        tmp_path, python_version="3.11.11", runtime_id="python-enhanced"
    )
    (tmp_path / "main.py").write_text(SOURCE, encoding="utf-8")
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=str(tmp_path),
        bufsize=0,
    )
    assert proc.stdin and proc.stdout
    q: Queue = Queue()
    threading.Thread(target=_read_loop, args=(proc.stdout, q), daemon=True).start()
    uri = (tmp_path / "main.py").as_uri()
    root = tmp_path.as_uri()

    def send(obj: dict) -> None:
        proc.stdin.write(lsp_service.encode_lsp_message(obj))
        proc.stdin.flush()

    def answer(msg: dict) -> None:
        if msg.get("method") and msg.get("id") is not None:
            method = msg["method"]
            result = None
            if method == "workspace/configuration":
                result = [None] * len((msg.get("params") or {}).get("items") or [])
            elif method == "workspace/workspaceFolders":
                result = [{"uri": root, "name": "t"}]
            send({"jsonrpc": "2.0", "id": msg["id"], "result": result})

    try:
        send(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "processId": None,
                    "rootUri": root,
                    "capabilities": {
                        "textDocument": {"completion": {"contextSupport": True}}
                    },
                },
            }
        )
        while True:
            msg = q.get(timeout=30)
            assert msg is not None
            if msg.get("id") == 1:
                break
            answer(msg)
        send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        send(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didOpen",
                "params": {
                    "textDocument": {
                        "uri": uri,
                        "languageId": "python",
                        "version": 1,
                        "text": SOURCE,
                    }
                },
            }
        )
        end = time.time() + 5
        while time.time() < end:
            try:
                msg = q.get(timeout=0.25)
            except Empty:
                continue
            if msg is None:
                break
            answer(msg)
            if msg.get("method") == "textDocument/publishDiagnostics":
                break

        t0 = time.time()
        send(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "textDocument/completion",
                "params": {
                    "textDocument": {"uri": uri},
                    "position": {"line": 1, "character": len("x = math.")},
                    "context": {"triggerKind": 2, "triggerCharacter": "."},
                },
            }
        )
        labels: list[str] = []
        while time.time() - t0 < 15:
            try:
                msg = q.get(timeout=1)
            except Empty:
                continue
            assert msg is not None
            answer(msg)
            if msg.get("id") == 2:
                result = msg.get("result")
                items = (
                    result
                    if isinstance(result, list)
                    else (result or {}).get("items") or []
                )
                labels = [str(i.get("label")) for i in items]
                break
        assert labels, "direct Pyright returned no completion items"
        assert any(x in labels for x in ("sqrt", "sin", "cos"))
        assert time.time() - t0 < 12
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


def test_b_fastapi_websocket_math_completion():
    """Live gateway over a real uvicorn port — TestClient cannot drive the asyncio pump."""
    pytest.importorskip("websockets")
    import asyncio

    import uvicorn
    import websockets

    if not lsp_service._pyright_available():
        pytest.skip("pyright-langserver not installed")

    import socket

    host = "127.0.0.1"
    with socket.socket() as s:
        s.bind((host, 0))
        port = s.getsockname()[1]
    base = f"http://{host}:{port}"
    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    # Wait until HTTP is up
    for _ in range(50):
        try:
            if requests.get(f"{base}/api/v1/health/live", timeout=0.5).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        server.should_exit = True
        pytest.fail("uvicorn failed to start")

    try:
        headers = _auth_headers_via(base)
        project = requests.post(
            f"{base}/api/v1/projects",
            headers=headers,
            json={
                "name": f"WS Complete {uuid4().hex[:6]}",
                "python_version": "3.11.11",
            },
            timeout=60,
        ).json()
        ticket = requests.post(
            f"{base}/api/v1/lsp/ticket",
            headers=headers,
            json={"project_id": project["id"]},
            timeout=120,
        ).json()
        assert ticket.get("ticket")
        assert ticket.get("pyright_available") is True

        async def _run() -> list[str]:
            uri = f"ws://{host}:{port}/api/v1/lsp/ws?ticket={ticket['ticket']}"
            async with websockets.connect(uri, open_timeout=30, max_size=8_000_000) as ws:
                raw = await asyncio.wait_for(ws.recv(), timeout=60)
                session = json.loads(raw)
                assert session.get("method") == "$/btccode/session"
                root_uri = session["params"]["rootUri"]
                document_uri = (
                    session["params"].get("documentUri")
                    or f"{root_uri.rstrip('/')}/main.py"
                )
                _assert_tenant_workspace_uris(root_uri, document_uri)

                # Minimal initialize — do not advertise workspaceFolders (stalls
                # pyright after didOpen). Gateway also strips that capability.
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
                                    "textDocument": {
                                        "completion": {"contextSupport": True},
                                        "synchronization": {"didSave": True},
                                    },
                                },
                            },
                        }
                    )
                )
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
                    if msg.get("id") == 1 and ("result" in msg or "error" in msg):
                        assert "result" in msg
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
                                    "text": SOURCE,
                                }
                            },
                        }
                    )
                )
                # Keep draining notifications so the gateway outbound queue cannot stall.
                drain_until = time.time() + 1.5
                while time.time() < drain_until:
                    try:
                        raw_msg = await asyncio.wait_for(ws.recv(), timeout=0.2)
                        json.loads(raw_msg)
                    except asyncio.TimeoutError:
                        continue

                t0 = time.time()
                await ws.send(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "method": "textDocument/completion",
                            "params": {
                                "textDocument": {"uri": document_uri},
                                "position": {
                                    "line": 1,
                                    "character": len("x = math."),
                                },
                                "context": {
                                    "triggerKind": 2,
                                    "triggerCharacter": ".",
                                },
                            },
                        }
                    )
                )
                while time.time() - t0 < 15:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
                    if msg.get("id") == 2:
                        assert "error" not in msg, msg.get("error")
                        result = msg.get("result")
                        items = (
                            result
                            if isinstance(result, list)
                            else (result or {}).get("items") or []
                        )
                        labels = [str(i.get("label")) for i in items]
                        assert time.time() - t0 < 12
                        return labels
                raise AssertionError("no completion response for id=2")

        labels = asyncio.run(_run())
        assert labels, "WebSocket gateway returned no completion items"
        assert any(x in labels for x in ("sqrt", "sin", "cos")), labels[:30]

        # Regression: client still sending the old stalling initialize must work
        # because the gateway strips workspaceFolders before talking to Pyright.
        ticket2 = requests.post(
            f"{base}/api/v1/lsp/ticket",
            headers=headers,
            json={"project_id": project["id"]},
            timeout=120,
        ).json()

        async def _run_legacy_init() -> list[str]:
            uri = f"ws://{host}:{port}/api/v1/lsp/ws?ticket={ticket2['ticket']}"
            async with websockets.connect(uri, open_timeout=30, max_size=8_000_000) as ws:
                session = json.loads(await asyncio.wait_for(ws.recv(), timeout=60))
                root_uri = session["params"]["rootUri"]
                document_uri = (
                    session["params"].get("documentUri")
                    or f"{root_uri.rstrip('/')}/main.py"
                )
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
                                    "textDocument": {
                                        "completion": {"contextSupport": True}
                                    },
                                    "workspace": {
                                        "workspaceFolders": True,
                                        "configuration": True,
                                    },
                                },
                                "workspaceFolders": [
                                    {"uri": root_uri, "name": "project"}
                                ],
                            },
                        }
                    )
                )
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
                    if msg.get("id") == 1 and "result" in msg:
                        break
                await ws.send(
                    json.dumps({"jsonrpc": "2.0", "method": "initialized", "params": {}})
                )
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
                                    "text": SOURCE,
                                }
                            },
                        }
                    )
                )
                await asyncio.sleep(1.0)
                t0 = time.time()
                await ws.send(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "method": "textDocument/completion",
                            "params": {
                                "textDocument": {"uri": document_uri},
                                "position": {
                                    "line": 1,
                                    "character": len("x = math."),
                                },
                                "context": {
                                    "triggerKind": 2,
                                    "triggerCharacter": ".",
                                },
                            },
                        }
                    )
                )
                while time.time() - t0 < 15:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
                    if msg.get("id") == 2:
                        result = msg.get("result")
                        items = (
                            result
                            if isinstance(result, list)
                            else (result or {}).get("items") or []
                        )
                        return [str(i.get("label")) for i in items]
                raise AssertionError("legacy initialize: no completion for id=2")

        legacy_labels = asyncio.run(_run_legacy_init())
        assert any(x in legacy_labels for x in ("sqrt", "sin", "cos")), legacy_labels[:30]
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def _start_live_server():
    pytest.importorskip("websockets")
    import socket

    import uvicorn

    if not lsp_service._pyright_available():
        pytest.skip("pyright-langserver not installed")

    host = "127.0.0.1"
    with socket.socket() as s:
        s.bind((host, 0))
        port = s.getsockname()[1]
    base = f"http://{host}:{port}"
    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        try:
            if requests.get(f"{base}/api/v1/health/live", timeout=0.5).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        server.should_exit = True
        pytest.fail("uvicorn failed to start")
    return host, port, base, server, thread


def test_b_websocket_completion_after_didchange_flush():
    """Regression: completion immediately after didChange must not return [].

    Reproduces the Monaco race where trigger-on-`.` fires before debounced sync —
    EC2 logged items=0 duration_ms=2 with a matching response id.
    """
    import asyncio

    import websockets

    host, port, base, server, thread = _start_live_server()
    try:
        headers = _auth_headers_via(base)
        project = requests.post(
            f"{base}/api/v1/projects",
            headers=headers,
            json={"name": f"WS Flush {uuid4().hex[:6]}", "python_version": "3.11.11"},
            timeout=60,
        ).json()
        ticket = requests.post(
            f"{base}/api/v1/lsp/ticket",
            headers=headers,
            json={"project_id": project["id"]},
            timeout=120,
        ).json()

        async def _run() -> list[str]:
            uri = f"ws://{host}:{port}/api/v1/lsp/ws?ticket={ticket['ticket']}"
            async with websockets.connect(uri, open_timeout=30, max_size=8_000_000) as ws:
                session = json.loads(await asyncio.wait_for(ws.recv(), timeout=60))
                root_uri = session["params"]["rootUri"]
                document_uri = session["params"].get("documentUri") or (
                    f"{root_uri.rstrip('/')}/main.py"
                )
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
                                    "textDocument": {
                                        "completion": {"contextSupport": True}
                                    }
                                },
                            },
                        }
                    )
                )
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
                    if msg.get("id") == 1 and "result" in msg:
                        break
                await ws.send(
                    json.dumps({"jsonrpc": "2.0", "method": "initialized", "params": {}})
                )
                # Open WITHOUT the trailing dot — mirrors stale Monaco→LSP buffer.
                stale = "import math\nx = math\n"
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
                                    "text": stale,
                                }
                            },
                        }
                    )
                )
                await asyncio.sleep(0.3)
                # Flush full document then complete immediately (frontend syncDocument).
                await ws.send(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "method": "textDocument/didChange",
                            "params": {
                                "textDocument": {
                                    "uri": document_uri,
                                    "version": 2,
                                },
                                "contentChanges": [{"text": SOURCE}],
                            },
                        }
                    )
                )
                await ws.send(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "method": "textDocument/completion",
                            "params": {
                                "textDocument": {"uri": document_uri},
                                "position": {
                                    "line": 1,
                                    "character": len("x = math."),
                                },
                                "context": {
                                    "triggerKind": 2,
                                    "triggerCharacter": ".",
                                },
                            },
                        }
                    )
                )
                t0 = time.time()
                while time.time() - t0 < 15:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
                    if msg.get("id") == 2:
                        result = msg.get("result")
                        items = (
                            result
                            if isinstance(result, list)
                            else (result or {}).get("items") or []
                        )
                        return [str(i.get("label")) for i in items]
                raise AssertionError("no completion after didChange flush")

        labels = asyncio.run(_run())
        assert labels, "expected math completions after didChange flush"
        assert any(x in labels for x in ("sqrt", "sin", "cos")), labels[:40]
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_b_websocket_numpy_pandas_completions(tmp_path: Path, monkeypatch):
    """Authenticated WS completions for np./pd. against a fake analysis site-packages."""
    import asyncio

    import websockets

    shared = tmp_path / "analysis-site-packages"
    # Minimal importable packages so Pyright resolves attributes from library code.
    (shared / "numpy").mkdir(parents=True)
    (shared / "numpy" / "__init__.py").write_text(
        "def mean(a):\n    ...\n\ndef array(a):\n    ...\n\ndef zeros(shape):\n    ...\n",
        encoding="utf-8",
    )
    (shared / "pandas").mkdir(parents=True)
    (shared / "pandas" / "__init__.py").write_text(
        "class DataFrame:\n    pass\n\ndef read_csv(path):\n    ...\n",
        encoding="utf-8",
    )
    (shared / "sklearn" / "linear_model").mkdir(parents=True)
    (shared / "sklearn" / "__init__.py").write_text("", encoding="utf-8")
    (shared / "sklearn" / "linear_model" / "__init__.py").write_text(
        "class LinearRegression:\n    pass\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("ANALYSIS_SITE_PACKAGES", str(shared))
    # Bypass resolve-equality guard for this temp path.
    monkeypatch.setattr(
        lsp_service,
        "_server_controlled_analysis_candidates",
        lambda: [str(shared)],
    )
    monkeypatch.setattr(
        lsp_service,
        "_is_server_controlled_analysis_path",
        lambda path: Path(path).resolve() == shared.resolve(),
    )

    host, port, base, server, thread = _start_live_server()
    try:
        headers = _auth_headers_via(base)
        project = requests.post(
            f"{base}/api/v1/projects",
            headers=headers,
            json={
                "name": f"WS NP PD {uuid4().hex[:6]}",
                "python_version": "3.11.11",
            },
            timeout=60,
        ).json()
        ticket = requests.post(
            f"{base}/api/v1/lsp/ticket",
            headers=headers,
            json={"project_id": project["id"]},
            timeout=120,
        ).json()
        assert ticket.get("shared_analysis") is True

        np_source = "import numpy as np\nx = np.\n"
        pd_source = "import pandas as pd\nx = pd.\n"
        sk_source = "from sklearn import linear_model\nx = linear_model.\n"

        async def _complete(source: str, needle: tuple[str, ...]) -> list[str]:
            # Fresh ticket per document to avoid cross-talk.
            t = requests.post(
                f"{base}/api/v1/lsp/ticket",
                headers=headers,
                json={"project_id": project["id"]},
                timeout=120,
            ).json()
            uri = f"ws://{host}:{port}/api/v1/lsp/ws?ticket={t['ticket']}"
            async with websockets.connect(uri, open_timeout=30, max_size=8_000_000) as ws:
                session = json.loads(await asyncio.wait_for(ws.recv(), timeout=60))
                root_uri = session["params"]["rootUri"]
                document_uri = session["params"].get("documentUri") or (
                    f"{root_uri.rstrip('/')}/main.py"
                )
                _assert_tenant_workspace_uris(root_uri, document_uri)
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
                                    "textDocument": {
                                        "completion": {"contextSupport": True}
                                    }
                                },
                            },
                        }
                    )
                )
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
                    if msg.get("id") == 1 and "result" in msg:
                        break
                await ws.send(
                    json.dumps({"jsonrpc": "2.0", "method": "initialized", "params": {}})
                )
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
                # Allow analysis of third-party modules.
                await asyncio.sleep(1.5)
                line = source.strip().splitlines()[-1]
                await ws.send(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "method": "textDocument/completion",
                            "params": {
                                "textDocument": {"uri": document_uri},
                                "position": {
                                    "line": 1,
                                    "character": len(line),
                                },
                                "context": {
                                    "triggerKind": 2,
                                    "triggerCharacter": ".",
                                },
                            },
                        }
                    )
                )
                t0 = time.time()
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
                        assert labels, f"empty completions for {needle}"
                        assert any(n in labels for n in needle), labels[:50]
                        return labels
                raise AssertionError(f"no completion for {needle}")

        asyncio.run(_complete(np_source, ("mean", "array", "zeros")))
        asyncio.run(_complete(pd_source, ("DataFrame", "read_csv")))
        asyncio.run(_complete(sk_source, ("LinearRegression",)))
        # Ticket already consumed above; first ticket unused is fine.
        _ = ticket
    finally:
        server.should_exit = True
        thread.join(timeout=5)
