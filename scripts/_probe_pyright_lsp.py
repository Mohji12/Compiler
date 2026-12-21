"""One-off probe: direct Pyright stdio completion (not imported by app)."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from app.services import lsp_service


async def main() -> None:
    td = Path(tempfile.mkdtemp())
    lsp_service.ensure_workspace_config(
        td, python_version="3.11.11", runtime_id="python-enhanced"
    )
    source = "import math\nmath.\n"
    (td / "main.py").write_text(source, encoding="utf-8")
    cmd = lsp_service._pyright_cmd()
    print("cmd", cmd)
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=str(td),
    )
    reader = lsp_service.LspFrameReader(proc.stdout)
    uri = (td / "main.py").as_uri()
    root = td.as_uri()
    stderr_lines: list[str] = []

    async def pump_stderr() -> None:
        assert proc.stderr is not None
        while True:
            line = await proc.stderr.readline()
            if not line:
                break
            text = line.decode("utf-8", errors="replace").rstrip()
            stderr_lines.append(text)
            print("stderr:", text[:200])

    err_task = asyncio.create_task(pump_stderr())
    stdin_lock = asyncio.Lock()

    async def send(obj: dict) -> None:
        assert proc.stdin is not None
        async with stdin_lock:
            proc.stdin.write(lsp_service.encode_lsp_message(obj))
            await proc.stdin.drain()
        print(">>", obj.get("method") or f"id={obj.get('id')} result={('result' in obj)}")

    async def answer_server_request(msg: dict) -> None:
        method = msg.get("method")
        msg_id = msg.get("id")
        if not method or msg_id is None:
            return
        result = None
        if method == "workspace/configuration":
            result = [None] * len((msg.get("params") or {}).get("items") or [])
        elif method == "workspace/workspaceFolders":
            result = [{"uri": root, "name": "t"}]
        elif method == "window/workDoneProgress/create":
            result = None
        elif method == "client/registerCapability":
            result = None
        await send({"jsonrpc": "2.0", "id": msg_id, "result": result})

    async def recv(timeout: float = 30.0) -> dict:
        msg = await asyncio.wait_for(reader.read_message(), timeout=timeout)
        assert msg is not None
        kind = msg.get("method") or f"response id={msg.get('id')}"
        print("<<", kind)
        return msg

    await send(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "processId": None,
                "rootUri": root,
                "capabilities": {
                    "textDocument": {
                        "completion": {
                            "completionItem": {"snippetSupport": False},
                            "contextSupport": True,
                        },
                        "synchronization": {"didSave": True},
                    },
                    "workspace": {
                        "workspaceFolders": True,
                        "configuration": True,
                    },
                    "window": {"workDoneProgress": True},
                },
                "workspaceFolders": [{"uri": root, "name": "t"}],
            },
        }
    )
    while True:
        msg = await recv()
        if msg.get("id") == 1 and ("result" in msg or "error" in msg):
            break
        if msg.get("method") and msg.get("id") is not None:
            await answer_server_request(msg)

    await send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
    await send(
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

    # Wait for diagnostics / background analysis while answering server requests
    deadline = asyncio.get_event_loop().time() + 5
    while asyncio.get_event_loop().time() < deadline:
        try:
            msg = await asyncio.wait_for(reader.read_message(), timeout=0.5)
        except asyncio.TimeoutError:
            continue
        if msg is None:
            break
        print("<<", msg.get("method") or f"response id={msg.get('id')}")
        if msg.get("method") and msg.get("id") is not None:
            await answer_server_request(msg)

    await send(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "textDocument/completion",
            "params": {
                "textDocument": {"uri": uri},
                "position": {"line": 1, "character": 5},
                "context": {"triggerKind": 2, "triggerCharacter": "."},
            },
        }
    )
    got = False
    for _ in range(60):
        msg = await recv(timeout=20)
        if msg.get("method") and msg.get("id") is not None:
            await answer_server_request(msg)
            continue
        if msg.get("id") == 2:
            result = msg.get("result")
            items = result if isinstance(result, list) else (result or {}).get("items") or []
            labels = [i.get("label") for i in items[:25]]
            print("COMPLETION_COUNT", len(items))
            print("SAMPLE", labels)
            got = True
            break
    if not got:
        print("NO_COMPLETION_RESPONSE")
        print("stderr_tail", stderr_lines[-10:])

    err_task.cancel()
    proc.terminate()
    try:
        await asyncio.wait_for(proc.wait(), timeout=2)
    except Exception:
        proc.kill()


if __name__ == "__main__":
    asyncio.run(main())
