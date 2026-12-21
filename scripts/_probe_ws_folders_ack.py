"""Test whether answering workspace/workspaceFolders after initialized unblocks didOpen."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from app.services import lsp_service


async def run(label: str, ack_folders: bool, folders_result) -> None:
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
        print(">>", obj.get("method") or f"id={obj.get('id')} result={('result' in obj)}", flush=True)

    async def recv(timeout: float = 10.0) -> dict:
        return await asyncio.wait_for(reader.read_message(), timeout=timeout)

    params = {
        "processId": None,
        "rootUri": root,
        "capabilities": {
            "textDocument": {"completion": {"contextSupport": True}},
            "workspace": {"workspaceFolders": True},
        },
        "workspaceFolders": [{"uri": root, "name": "project"}],
    }
    await send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params})
    while True:
        msg = await recv()
        print("<<", msg.get("method") or f"id={msg.get('id')}", flush=True)
        if msg.get("id") == 1:
            break
        if msg.get("method") and msg.get("id") is not None:
            await send({"jsonrpc": "2.0", "id": msg["id"], "result": None})

    await send({"jsonrpc": "2.0", "method": "initialized", "params": {}})

    if ack_folders:
        # Drain server requests that arrive after initialized before didOpen.
        try:
            while True:
                msg = await recv(3)
                print("<<post-init", msg.get("method") or f"id={msg.get('id')}", flush=True)
                if msg.get("method") and msg.get("id") is not None:
                    method = msg["method"]
                    result = None
                    if method == "workspace/workspaceFolders":
                        result = folders_result
                    elif method == "workspace/configuration":
                        result = [None] * len((msg.get("params") or {}).get("items") or [])
                    await send({"jsonrpc": "2.0", "id": msg["id"], "result": result})
        except asyncio.TimeoutError:
            print("no more post-init messages", flush=True)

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
        for _ in range(8):
            msg = await recv(2)
            got = True
            print("<<after-open", msg.get("method") or f"id={msg.get('id')}", flush=True)
            if msg.get("method") and msg.get("id") is not None:
                method = msg["method"]
                result = None
                if method == "workspace/workspaceFolders":
                    result = folders_result
                elif method == "workspace/configuration":
                    result = [None] * len((msg.get("params") or {}).get("items") or [])
                await send({"jsonrpc": "2.0", "id": msg["id"], "result": result})
    except asyncio.TimeoutError:
        pass
    if not got:
        print("NO_MESSAGES_AFTER_DIDOPEN", flush=True)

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
            msg = await recv(10)
            print("<<comp", msg.get("method") or f"id={msg.get('id')}", flush=True)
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
                print(label, "COUNT", len(items), flush=True)
                break
    except asyncio.TimeoutError:
        print(label, "COMPLETION_TIMEOUT", flush=True)

    try:
        proc.kill()
    except Exception:
        pass
    try:
        await asyncio.wait_for(proc.wait(), timeout=3)
    except Exception:
        pass


async def main() -> None:
    td_placeholder = Path(tempfile.mkdtemp()).resolve().as_uri()
    await run("ack_null", ack_folders=True, folders_result=None)
    await run(
        "ack_list",
        ack_folders=True,
        folders_result=[{"uri": "file:///will-replace", "name": "project"}],
    )


if __name__ == "__main__":
    async def _main() -> None:
        # ack with proper folder list matching root
        for label, result_builder in [
            ("no_drain_before_open", None),  # special-cased below
            ("ack_list", "list"),
            ("ack_null", "null"),
            ("ack_empty", "empty"),
        ]:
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
                print(">>", label, obj.get("method") or f"id={obj.get('id')}", flush=True)

            async def recv(timeout: float = 10.0) -> dict:
                return await asyncio.wait_for(reader.read_message(), timeout=timeout)

            def folder_result():
                if result_builder == "list":
                    return [{"uri": root, "name": "project"}]
                if result_builder == "empty":
                    return []
                if result_builder == "null":
                    return None
                return [{"uri": root, "name": "project"}]

            async def answer_server(msg: dict) -> None:
                if not (msg.get("method") and msg.get("id") is not None):
                    return
                method = msg["method"]
                result = None
                if method == "workspace/workspaceFolders":
                    result = folder_result()
                elif method == "workspace/configuration":
                    result = [None] * len((msg.get("params") or {}).get("items") or [])
                await send({"jsonrpc": "2.0", "id": msg["id"], "result": result})

            params = {
                "processId": None,
                "rootUri": root,
                "capabilities": {
                    "textDocument": {"completion": {"contextSupport": True}},
                    "workspace": {"workspaceFolders": True},
                },
                "workspaceFolders": [{"uri": root, "name": "project"}],
            }
            await send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params})
            while True:
                msg = await recv()
                print("<<", label, msg.get("method") or f"id={msg.get('id')}", flush=True)
                if msg.get("id") == 1:
                    break
                await answer_server(msg)

            await send({"jsonrpc": "2.0", "method": "initialized", "params": {}})

            if label != "no_drain_before_open":
                try:
                    while True:
                        msg = await recv(2.5)
                        print(
                            "<<post-init",
                            label,
                            msg.get("method") or f"id={msg.get('id')}",
                            flush=True,
                        )
                        await answer_server(msg)
                except asyncio.TimeoutError:
                    print(label, "post-init drain done", flush=True)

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
                for _ in range(8):
                    msg = await recv(2)
                    got = True
                    print(
                        "<<after-open",
                        label,
                        msg.get("method") or f"id={msg.get('id')}",
                        flush=True,
                    )
                    await answer_server(msg)
            except asyncio.TimeoutError:
                pass
            if not got:
                print(label, "NO_MESSAGES_AFTER_DIDOPEN", flush=True)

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
                    msg = await recv(10)
                    print(
                        "<<comp",
                        label,
                        msg.get("method") or f"id={msg.get('id')}",
                        flush=True,
                    )
                    if msg.get("method") and msg.get("id") is not None:
                        await answer_server(msg)
                        continue
                    if msg.get("id") == 2:
                        result = msg.get("result")
                        items = (
                            result
                            if isinstance(result, list)
                            else (result or {}).get("items") or []
                        )
                        print(label, "COUNT", len(items), flush=True)
                        break
            except asyncio.TimeoutError:
                print(label, "COMPLETION_TIMEOUT", flush=True)

            try:
                proc.kill()
            except Exception:
                pass
            try:
                await asyncio.wait_for(proc.wait(), timeout=3)
            except Exception:
                pass

    asyncio.run(_main())
