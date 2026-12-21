from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from queue import Empty, Queue

from app.services import lsp_service


def speak(td: Path, timeout: float = 20) -> str:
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
    deadline = time.time() + timeout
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
            proc.terminate()
            return f"OK {len(items)}"
    proc.terminate()
    return "FAIL"


def case(label: str, *, venv: bool, extra: Path | None, exclude: bool) -> None:
    td = Path(tempfile.mkdtemp())
    cfg = {
        "pythonVersion": "3.11",
        "typeCheckingMode": "basic",
        "useLibraryCodeForTypes": True,
        "reportMissingImports": True,
        "reportMissingModuleSource": "warning",
        "executionEnvironments": [{"root": "."}],
    }
    if extra is not None:
        cfg["extraPaths"] = [str(extra)]
        cfg["executionEnvironments"][0]["extraPaths"] = [str(extra)]
    if exclude:
        cfg["exclude"] = ["**/.analysis-venv", "**/.analysis-venv/**"]
    (td / "pyrightconfig.json").write_text(json.dumps(cfg), encoding="utf-8")
    if venv:
        lsp_service.ensure_analysis_venv(td)
    print(label, speak(td))


def main() -> None:
    # Path with spaces (user profile temp)
    spaced = Path(tempfile.mkdtemp()) / "shared site"
    spaced.mkdir()
    # Path without spaces under C:\Temp if possible
    nospace_root = Path("C:/Temp") if Path("C:/Temp").exists() else Path(tempfile.gettempdir())
    nospace = nospace_root / f"btc_pyright_{int(time.time())}"
    nospace.mkdir(parents=True, exist_ok=True)
    shared_ns = nospace / "shared"
    shared_ns.mkdir()

    case("full+venv+noextra", venv=True, extra=None, exclude=False)
    case("full+venv+spaced_extra", venv=True, extra=spaced, exclude=False)
    case("full+venv+spaced_extra+exclude", venv=True, extra=spaced, exclude=True)
    case("full+novenv+spaced_extra", venv=False, extra=spaced, exclude=False)
    case("full+venv+nospace_extra", venv=True, extra=shared_ns, exclude=False)
    case("full+venv+nospace_extra+exclude", venv=True, extra=shared_ns, exclude=True)


if __name__ == "__main__":
    main()
