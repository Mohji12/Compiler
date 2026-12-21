"""Long-wait probe: full generated config + venv; measure completion latency."""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from queue import Empty, Queue

from app.services import lsp_service


def main() -> None:
    td = Path(tempfile.mkdtemp())
    lsp_service.ensure_workspace_config(
        td, python_version="3.11.11", runtime_id="python-enhanced"
    )
    lsp_service.ensure_analysis_venv(td)
    source = "import math\nx = math."
    (td / "main.py").write_text(source + "\n", encoding="utf-8")
    print((td / "pyrightconfig.json").read_text(encoding="utf-8"))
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
        target=lambda: [
            print("stderr:", x.decode("utf-8", "replace")[:200])
            for x in iter(proc.stderr.readline, b"")
        ],
        daemon=True,
    ).start()

    uri = (td / "main.py").as_uri()
    root = td.as_uri()

    def send(obj: dict) -> None:
        proc.stdin.write(lsp_service.encode_lsp_message(obj))
        proc.stdin.flush()
        print(f"{time.time():.1f} >>", obj.get("method") or f"id={obj.get('id')}")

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
        print(f"{time.time():.1f} <<", msg.get("method") or f"response id={msg.get('id')}")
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
                    "text": source + "\n",
                }
            },
        }
    )

    # Wait until diagnostics arrive (analysis progressed) OR 60s
    t0 = time.time()
    got_diag = False
    while time.time() - t0 < 60:
        try:
            msg = q.get(timeout=1)
        except Empty:
            continue
        if msg is None:
            print("EOF")
            return
        print(f"{time.time():.1f} <<", msg.get("method") or f"response id={msg.get('id')}")
        answer(msg)
        if msg.get("method") == "textDocument/publishDiagnostics":
            got_diag = True
            break
    print("diagnostics_seen", got_diag, "elapsed", round(time.time() - t0, 2))

    t1 = time.time()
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
    while time.time() - t1 < 90:
        try:
            msg = q.get(timeout=2)
        except Empty:
            continue
        if msg is None:
            print("EOF during completion")
            break
        print(f"{time.time():.1f} <<", msg.get("method") or f"response id={msg.get('id')}")
        answer(msg)
        if msg.get("id") == 2:
            result = msg.get("result")
            items = result if isinstance(result, list) else (result or {}).get("items") or []
            print("COMPLETION_COUNT", len(items), "latency_s", round(time.time() - t1, 2))
            print("SAMPLE", [i.get("label") for i in items[:20]])
            break
    else:
        print("NO_COMPLETION after 90s")

    proc.terminate()
    proc.wait(timeout=3)


if __name__ == "__main__":
    main()
