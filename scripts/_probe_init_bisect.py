"""Bisect which initialize capability stalls Pyright after didOpen."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from app.services import lsp_service


async def trial(label: str, caps: dict, folders: bool = False) -> None:
    td = Path(tempfile.mkdtemp()).resolve()
    lsp_service.ensure_workspace_config(
        td, python_version="3.11.11", runtime_id="python-enhanced"
    )
    source = "import math\nx = math.\n"
    (td / "main.py").write_text(source, encoding="utf-8")
    proc = await asyncio.create_subprocess_exec(
        *lsp_service._pyright_cmd(),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        cwd=str(td),
        limit=1024 * 1024,
    )
    reader = lsp_service.LspFrameReader(proc.stdout)
    root = td.as_uri()
    uri = (td / "main.py").as_uri()

    async def send(obj: dict) -> None:
        assert proc.stdin is not None
        proc.stdin.write(lsp_service.encode_lsp_message(obj))
        await proc.stdin.drain()

    async def recv(timeout: float = 10.0) -> dict:
        return await asyncio.wait_for(reader.read_message(), timeout=timeout)

    params: dict = {"processId": None, "rootUri": root, "capabilities": caps}
    if folders:
        params["workspaceFolders"] = [{"uri": root, "name": "project"}]

    await send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params})
    while True:
        msg = await recv()
        if msg.get("id") == 1:
            break
        if msg.get("method") and msg.get("id") is not None:
            method = msg["method"]
            result = None
            if method == "workspace/configuration":
                result = [None] * len((msg.get("params") or {}).get("items") or [])
            elif method == "workspace/workspaceFolders":
                result = [{"uri": root, "name": "project"}]
            await send({"jsonrpc": "2.0", "id": msg["id"], "result": result})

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
    got = False
    try:
        for _ in range(6):
            msg = await recv(2)
            got = True
            mid = msg.get("method") or f"id={msg.get('id')}"
            print(" ", label, "after_open", mid, flush=True)
            if msg.get("method") and msg.get("id") is not None:
                await send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
    except asyncio.TimeoutError:
        pass

    await send(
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
    try:
        while True:
            msg = await recv(8)
            if msg.get("method") and msg.get("id") is not None:
                await send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
                continue
            if msg.get("id") == 2:
                result = msg.get("result")
                items = (
                    result
                    if isinstance(result, list)
                    else (result or {}).get("items") or []
                )
                print(label, "OK", len(items), "after_open=", got, flush=True)
                break
    except asyncio.TimeoutError:
        print(label, "TIMEOUT after_open=", got, flush=True)

    try:
        proc.kill()
    except Exception:
        pass
    try:
        await asyncio.wait_for(proc.wait(), timeout=3)
    except Exception:
        pass


async def main() -> None:
    await trial(
        "B_ws_folders_cap",
        {
            "textDocument": {"completion": {"contextSupport": True}},
            "workspace": {"workspaceFolders": True},
        },
        folders=True,
    )
    await trial(
        "C_config_cap",
        {
            "textDocument": {"completion": {"contextSupport": True}},
            "workspace": {"configuration": True},
        },
    )
    await trial(
        "D_both",
        {
            "textDocument": {"completion": {"contextSupport": True}},
            "workspace": {"workspaceFolders": True, "configuration": True},
        },
        folders=True,
    )
    await trial(
        "E_frontend_shape",
        {
            "textDocument": {
                "synchronization": {"didSave": True},
                "completion": {"contextSupport": True},
            },
            "workspace": {"workspaceFolders": True},
        },
        folders=True,
    )
    await trial(
        "F_gateway_inject",
        {
            "textDocument": {
                "synchronization": {"didSave": True},
                "completion": {"contextSupport": True},
            },
            "workspace": {"workspaceFolders": True, "configuration": True},
        },
        folders=True,
    )


if __name__ == "__main__":
    asyncio.run(main())
