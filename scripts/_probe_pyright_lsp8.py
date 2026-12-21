"""Check whether spaces in extraPaths or analysis-venv creation stalls completion."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from queue import Empty, Queue

from app.services import lsp_service


def speak(td: Path, timeout: float = 30) -> int:
    source = "import math\nx = math.\n"
    (td / "main.py").write_text(source, encoding="utf-8")
    proc = subprocess.Popen(
        lsp_service._pyright_cmd(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=str(td),
        bufsize=0,
    )
    assert proc.stdin and proc.stdout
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

    threading.Thread(target=reader, daemon=True).start()
    uri = (td / "main.py").as_uri()
    root = td.as_uri()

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

    send(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "processId": None,
                "rootUri": root,
                "capabilities": {
                    "textDocument": {"completion": {"contextSupport": True}},
                    "workspace": {"workspaceFolders": True, "configuration": True},
                },
                "workspaceFolders": [{"uri": root, "name": "t"}],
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
                "position": {"line": 1, "character": 9},
                "context": {"triggerKind": 2, "triggerCharacter": "."},
            },
        }
    )
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            msg = q.get(timeout=1)
        except Empty:
            continue
        if msg is None:
            break
        answer(msg)
        if msg.get("id") == 2:
            result = msg.get("result")
            items = result if isinstance(result, list) else (result or {}).get("items") or []
            proc.terminate()
            return len(items)
    proc.terminate()
    return -1


def main() -> None:
    # Mirror the failing pytest exactly
    td = Path(tempfile.mkdtemp())
    shared = td / "shared"
    shared.mkdir()
    os.environ["ANALYSIS_SITE_PACKAGES"] = str(shared)
    ws = td / "ws"
    ws.mkdir()
    lsp_service.ensure_workspace_config(
        ws, python_version="3.11.11", runtime_id="python-enhanced"
    )
    lsp_service.ensure_analysis_venv(ws)
    print("config", (ws / "pyrightconfig.json").read_text(encoding="utf-8"))
    n = speak(ws, timeout=45)
    print("RESULT", n)


if __name__ == "__main__":
    main()
