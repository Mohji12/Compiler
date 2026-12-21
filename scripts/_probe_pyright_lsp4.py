"""Probe with generated config + real analysis venv (matches production)."""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from queue import Empty, Queue

from app.services import lsp_service


def run(label: str, td: Path, source: str) -> None:
    print("===", label, "===")
    cmd = lsp_service._pyright_cmd()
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

    def reader() -> None:
        buf = bytearray()
        while True:
            chunk = proc.stdout.read(1)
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
                for line in header.split("\r\n"):
                    if line.lower().startswith("content-length:"):
                        length = int(line.split(":", 1)[1].strip())
                body_start = header_end + 4
                if len(buf) < body_start + length:
                    break
                body = bytes(buf[body_start : body_start + length])
                del buf[: body_start + length]
                q.put(json.loads(body.decode("utf-8")))

    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(
        target=lambda: [print("stderr:", l.decode("utf-8", "replace")[:200]) for l in iter(proc.stderr.readline, b"")],
        daemon=True,
    ).start()

    uri = (td / "main.py").as_uri()
    root = td.as_uri()

    def send(obj: dict) -> None:
        proc.stdin.write(lsp_service.encode_lsp_message(obj))
        proc.stdin.flush()
        print(">>", obj.get("method") or f"id={obj.get('id')}")

    def recv(timeout: float = 20.0):
        try:
            msg = q.get(timeout=timeout)
        except Empty as exc:
            raise TimeoutError("timeout") from exc
        if msg is None:
            raise EOFError("eof")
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
        msg = recv()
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
    end = time.time() + 4
    while time.time() < end:
        try:
            msg = q.get(timeout=0.25)
        except Empty:
            continue
        if msg is None:
            print("EOF")
            return
        print("<<", msg.get("method") or f"response id={msg.get('id')}")
        answer(msg)

    line = source.splitlines()[1]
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
    try:
        for _ in range(40):
            msg = recv(timeout=15)
            answer(msg)
            if msg.get("id") == 2:
                result = msg.get("result")
                items = result if isinstance(result, list) else (result or {}).get("items") or []
                print("COMPLETION_COUNT", len(items))
                print("SAMPLE", [i.get("label") for i in items[:15]])
                break
    except TimeoutError:
        print("NO_COMPLETION")
    proc.terminate()
    try:
        proc.wait(timeout=2)
    except Exception:
        proc.kill()


def main() -> None:
    source = "import math\nx = math."
    # Case A: generated config, NO venv directory
    td_a = Path(tempfile.mkdtemp())
    lsp_service.ensure_workspace_config(
        td_a, python_version="3.11.11", runtime_id="python-enhanced"
    )
    (td_a / "main.py").write_text(source + "\n", encoding="utf-8")
    print("config A", (td_a / "pyrightconfig.json").read_text(encoding="utf-8")[:400])
    try:
        run("config without venv dir", td_a, source + "\n")
    except Exception as exc:
        print("CASE A FAIL", type(exc).__name__, exc)

    # Case B: generated config + ensure_analysis_venv
    td_b = Path(tempfile.mkdtemp())
    lsp_service.ensure_workspace_config(
        td_b, python_version="3.11.11", runtime_id="python-enhanced"
    )
    lsp_service.ensure_analysis_venv(td_b)
    (td_b / "main.py").write_text(source + "\n", encoding="utf-8")
    try:
        run("config with analysis venv", td_b, source + "\n")
    except Exception as exc:
        print("CASE B FAIL", type(exc).__name__, exc)

    # Case C: config with extraPaths but WITHOUT venv keys
    td_c = Path(tempfile.mkdtemp())
    shared = td_c / "shared-site"
    shared.mkdir()
    (td_c / "pyrightconfig.json").write_text(
        json.dumps(
            {
                "pythonVersion": "3.11",
                "typeCheckingMode": "basic",
                "useLibraryCodeForTypes": True,
                "extraPaths": [str(shared)],
                "executionEnvironments": [{"root": ".", "extraPaths": [str(shared)]}],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (td_c / "main.py").write_text(source + "\n", encoding="utf-8")
    try:
        run("extraPaths without venv keys", td_c, source + "\n")
    except Exception as exc:
        print("CASE C FAIL", type(exc).__name__, exc)


if __name__ == "__main__":
    main()
