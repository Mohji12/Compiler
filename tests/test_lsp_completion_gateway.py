"""Integration: Pyright stdio completion must respond with real suggestions.

Reproduces the Phase 15.16 gateway failure mode where initialize succeeded but
textDocument/completion never returned when pyrightconfig referenced
``.analysis-venv``. Generated configs must not include venv keys; shared deps
use top-level extraPaths instead.
"""

from __future__ import annotations

import json
import subprocess
import threading
import time
from pathlib import Path
from queue import Empty, Queue

import pytest

from app.services import lsp_service


def _pyright_or_skip():
    if not lsp_service._pyright_available():
        pytest.skip("pyright-langserver not installed")
    return lsp_service._pyright_cmd()


def _speak_completion(workspace: Path, source: str, line: int, character: int) -> list[str]:
    cmd = _pyright_or_skip()
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(workspace),
        bufsize=0,
    )
    assert proc.stdin and proc.stdout and proc.stderr
    q: Queue = Queue()

    def reader() -> None:
        buf = bytearray()
        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                q.put(None)
                return
            buf.extend(chunk)
            while True:
                header_end = buf.find(b"\r\n\r\n")
                if header_end == -1:
                    break
                header = bytes(buf[:header_end]).decode("ascii", errors="ignore")
                length = 0
                for line_h in header.split("\r\n"):
                    if line_h.lower().startswith("content-length:"):
                        length = int(line_h.split(":", 1)[1].strip())
                body_start = header_end + 4
                if len(buf) < body_start + length:
                    break
                body = bytes(buf[body_start : body_start + length])
                del buf[: body_start + length]
                q.put(json.loads(body.decode("utf-8")))

    def stderr_drain() -> None:
        for _ in iter(proc.stderr.readline, b""):
            pass

    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(target=stderr_drain, daemon=True).start()

    uri = (workspace / "main.py").as_uri()
    root = workspace.as_uri()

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
                    # Keep initialize capabilities minimal in the stdio probe. Advertising
                    # workspace/configuration without a correct in-process reply loop was
                    # observed to stall completion on Windows CI hosts.
                    "capabilities": {
                        "textDocument": {"completion": {"contextSupport": True}},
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
                        "text": source,
                    }
                },
            }
        )

        # Allow analysis to start; answer any server requests.
        end = time.time() + 8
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

        send(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "textDocument/completion",
                "params": {
                    "textDocument": {"uri": uri},
                    "position": {"line": line, "character": character},
                    "context": {"triggerKind": 2, "triggerCharacter": "."},
                },
            }
        )
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                msg = q.get(timeout=1)
            except Empty:
                continue
            assert msg is not None, "Pyright stdout closed before completion response"
            answer(msg)
            if msg.get("id") == 2:
                result = msg.get("result")
                items = result if isinstance(result, list) else (result or {}).get("items") or []
                return [str(i.get("label")) for i in items]
        raise AssertionError("No textDocument/completion response within 30s")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


def test_generated_config_omits_venv_keys(tmp_path: Path, monkeypatch):
    shared = tmp_path / "shared-site"
    shared.mkdir()
    monkeypatch.setenv("ANALYSIS_SITE_PACKAGES", str(shared))
    ws = tmp_path / "ws"
    ws.mkdir()
    cfg = lsp_service.ensure_workspace_config(
        ws, python_version="3.11.11", runtime_id="python-enhanced"
    )
    assert "venv" not in cfg
    assert "venvPath" not in cfg
    assert str(shared.resolve()) in (cfg.get("extraPaths") or [])


def test_math_completion_with_generated_config(tmp_path: Path, monkeypatch):
    shared = tmp_path / "shared-site"
    shared.mkdir()
    monkeypatch.setenv("ANALYSIS_SITE_PACKAGES", str(shared))
    ws = tmp_path / "ws"
    ws.mkdir()
    # Create overlay venv first, then rewrite config so exclude/extraPaths are current.
    lsp_service.ensure_analysis_venv(ws)
    cfg = lsp_service.ensure_workspace_config(
        ws, python_version="3.11.11", runtime_id="python-enhanced"
    )
    assert "venv" not in cfg
    assert "**/.analysis-venv" in (cfg.get("exclude") or [])
    source = "import math\nx = math.\n"
    (ws / "main.py").write_text(source, encoding="utf-8")
    labels = _speak_completion(ws, source, line=1, character=len("x = math."))
    assert labels, "expected real Pyright completion items"
    assert any(label in {"sqrt", "sin", "cos", "pi", "tau"} for label in labels)


def test_rewriting_config_never_reintroduces_venv_keys(tmp_path: Path, monkeypatch):
    shared = tmp_path / "shared-site"
    shared.mkdir()
    monkeypatch.setenv("ANALYSIS_SITE_PACKAGES", str(shared))
    ws = tmp_path / "ws"
    ws.mkdir()
    # Simulate an old workspace that still has the stalling venv keys on disk.
    (ws / "pyrightconfig.json").write_text(
        json.dumps(
            {
                "pythonVersion": "3.8",
                "venvPath": ".",
                "venv": ".analysis-venv",
                "extraPaths": [],
            }
        ),
        encoding="utf-8",
    )
    for _ in range(3):
        cfg = lsp_service.ensure_workspace_config(
            ws, python_version="3.11.11", runtime_id="python-enhanced"
        )
        assert "venv" not in cfg
        assert "venvPath" not in cfg
        disk = json.loads((ws / "pyrightconfig.json").read_text(encoding="utf-8"))
        assert "venv" not in disk
        assert str(shared.resolve()) in (disk.get("extraPaths") or [])
