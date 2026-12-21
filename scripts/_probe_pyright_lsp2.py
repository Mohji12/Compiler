"""Probe using thread-based IO to rule out asyncio pipe issues on Windows."""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from queue import Empty, Queue

from app.services import lsp_service


def encode(obj: dict) -> bytes:
    return lsp_service.encode_lsp_message(obj)


def main() -> None:
    td = Path(tempfile.mkdtemp())
    lsp_service.ensure_workspace_config(
        td, python_version="3.11.11", runtime_id="python-enhanced"
    )
    source = "import math\nx = math.\n"
    (td / "main.py").write_text(source, encoding="utf-8")
    cmd = lsp_service._pyright_cmd()
    print("cmd", cmd)
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(td),
        bufsize=0,
    )
    assert proc.stdin and proc.stdout and proc.stderr
    q: Queue = Queue()
    stop = threading.Event()

    def reader() -> None:
        buf = bytearray()
        while not stop.is_set():
            chunk = proc.stdout.read(1)
            if not chunk:
                q.put(None)
                break
            buf.extend(chunk)
            while True:
                header_end = buf.find(b"\r\n\r\n")
                if header_end == -1:
                    break
                header = bytes(buf[:header_end]).decode("ascii", errors="ignore")
                length = 0
                for line in header.split("\r\n"):
                    if line.lower().startswith("content-length:"):
                        length = int(line.split(":", 1)[1].strip())
                body_start = header_end + 4
                if len(buf) < body_start + length:
                    break
                body = bytes(buf[body_start : body_start + length])
                del buf[: body_start + length]
                q.put(json.loads(body.decode("utf-8")))

    def stderr_reader() -> None:
        for line in iter(proc.stderr.readline, b""):
            print("stderr:", line.decode("utf-8", errors="replace").rstrip()[:240])

    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(target=stderr_reader, daemon=True).start()

    uri = (td / "main.py").as_uri()
    root = td.as_uri()

    def send(obj: dict) -> None:
        proc.stdin.write(encode(obj))
        proc.stdin.flush()
        print(">>", obj.get("method") or f"id={obj.get('id')}")

    def recv(timeout: float = 20.0):
        try:
            msg = q.get(timeout=timeout)
        except Empty:
            raise TimeoutError("no message")
        if msg is None:
            raise EOFError("stdout closed")
        print("<<", msg.get("method") or f"response id={msg.get('id')}")
        return msg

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
                "processId": proc.pid,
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
        msg = recv()
        if msg.get("id") == 1 and "result" in msg:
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
    # drain for a bit
    end = time.time() + 3
    while time.time() < end:
        try:
            msg = q.get(timeout=0.2)
        except Empty:
            continue
        if msg is None:
            break
        print("<<", msg.get("method") or f"response id={msg.get('id')}")
        answer(msg)

    # position after "math." on line 1: "x = math." -> char index after dot
    line = "x = math."
    send(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "textDocument/completion",
            "params": {
                "textDocument": {"uri": uri},
                "position": {"line": 1, "character": len(line)},
                "context": {"triggerKind": 2, "triggerCharacter": "."},
            },
        }
    )
    for _ in range(50):
        msg = recv(timeout=15)
        answer(msg)
        if msg.get("id") == 2:
            result = msg.get("result")
            items = result if isinstance(result, list) else (result or {}).get("items") or []
            print("COMPLETION_COUNT", len(items))
            print("SAMPLE", [i.get("label") for i in items[:20]])
            break
    else:
        print("NO_COMPLETION")

    stop.set()
    proc.terminate()
    proc.wait(timeout=3)


if __name__ == "__main__":
    main()
