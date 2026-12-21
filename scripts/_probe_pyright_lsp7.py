"""Confirm .analysis-venv presence stalls Pyright unless excluded."""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from queue import Empty, Queue

from app.services import lsp_service


def run(label: str, config: dict, with_venv: bool) -> None:
    td = Path(tempfile.mkdtemp())
    (td / "pyrightconfig.json").write_text(json.dumps(config), encoding="utf-8")
    if with_venv:
        lsp_service.ensure_analysis_venv(td)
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
            send({"jsonrpc": "2.0", "id": msg["id"], "result": None})

    send(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "processId": None,
                "rootUri": root,
                "capabilities": {"textDocument": {"completion": {}}},
            },
        }
    )
    while True:
        msg = q.get(timeout=20)
        if msg and msg.get("id") == 1:
            break
        if msg:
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
    end = time.time() + 3
    while time.time() < end:
        try:
            msg = q.get(timeout=0.2)
        except Empty:
            continue
        if msg:
            answer(msg)
    send(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "textDocument/completion",
            "params": {
                "textDocument": {"uri": uri},
                "position": {"line": 1, "character": 9},
            },
        }
    )
    ok = False
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            msg = q.get(timeout=0.5)
        except Empty:
            continue
        if not msg:
            break
        answer(msg)
        if msg.get("id") == 2:
            result = msg.get("result")
            items = result if isinstance(result, list) else (result or {}).get("items") or []
            print(label, "OK", len(items))
            ok = True
            break
    if not ok:
        print(label, "FAIL")
    proc.terminate()
    try:
        proc.wait(timeout=2)
    except Exception:
        proc.kill()


def main() -> None:
    base = {"pythonVersion": "3.11", "typeCheckingMode": "basic"}
    run("no_venv", base, with_venv=False)
    run("venv_present_no_exclude", base, with_venv=True)
    run(
        "venv_present_with_exclude",
        {**base, "exclude": ["**/.analysis-venv", "**/.analysis-venv/**"]},
        with_venv=True,
    )


if __name__ == "__main__":
    main()
