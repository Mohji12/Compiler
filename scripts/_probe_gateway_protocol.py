"""Compare minimal vs gateway-like initialize against pyright --stdio."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from app.services import lsp_service


async def run(label: str, init_params: dict) -> None:
    print("===", label, flush=True)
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
        stderr=asyncio.subprocess.PIPE,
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
        print(">>", obj.get("method") or f"id={obj.get('id')}", flush=True)

    async def recv(timeout: float = 15.0) -> dict | None:
        return await asyncio.wait_for(reader.read_message(), timeout=timeout)

    async def drain_stderr() -> None:
        assert proc.stderr is not None
        while True:
            line = await proc.stderr.readline()
            if not line:
                return
            print("stderr:", line.decode("utf-8", "replace")[:160], flush=True)

    err_task = asyncio.create_task(drain_stderr())
    try:
        await send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": init_params})
        while True:
            msg = await recv()
            assert msg is not None
            print("<<", msg.get("method") or f"id={msg.get('id')}", flush=True)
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
        got_after_open = False
        try:
            for _ in range(8):
                msg = await recv(timeout=2)
                if msg is None:
                    break
                got_after_open = True
                print("<<after-open", msg.get("method") or f"id={msg.get('id')}", flush=True)
                if msg.get("method") and msg.get("id") is not None:
                    await send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
        except asyncio.TimeoutError:
            pass
        if not got_after_open:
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
                msg = await recv(timeout=12)
                assert msg is not None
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
                    print("COUNT", len(items), flush=True)
                    break
        except asyncio.TimeoutError:
            print("COMPLETION_TIMEOUT", flush=True)
    finally:
        err_task.cancel()
        proc.terminate()
        try:
            await asyncio.wait_for(proc.wait(), timeout=2)
        except Exception:
            proc.kill()


async def main() -> None:
    td_uri_placeholder = "file:///tmp/x"  # replaced per run inside run()
    await run(
        "minimal",
        {
            "processId": None,
            "rootUri": td_uri_placeholder,
            "capabilities": {"textDocument": {"completion": {"contextSupport": True}}},
        },
    )


async def main2() -> None:
    # Rebuild with correct rootUri inside each run — fix minimal properly
    print("redo with proper roots", flush=True)


if __name__ == "__main__":
    async def _all() -> None:
        # Patch run to set rootUri correctly inside
        async def run_fixed(label: str, build_params) -> None:
            print("===", label, flush=True)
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
                print(">>", obj.get("method") or f"id={obj.get('id')}", flush=True)

            async def recv(timeout: float = 15.0):
                return await asyncio.wait_for(reader.read_message(), timeout=timeout)

            params = build_params(root)
            await send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params})
            while True:
                msg = await recv()
                assert msg is not None
                print("<<", msg.get("method") or f"id={msg.get('id')}", flush=True)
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
                for _ in range(8):
                    msg = await recv(timeout=2)
                    if not msg:
                        break
                    got = True
                    print("<<after-open", msg.get("method") or f"id={msg.get('id')}", flush=True)
                    if msg.get("method") and msg.get("id") is not None:
                        await send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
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
                    msg = await recv(timeout=12)
                    assert msg is not None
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
                        print("COUNT", len(items), flush=True)
                        break
            except asyncio.TimeoutError:
                print("COMPLETION_TIMEOUT", flush=True)
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=2)
            except Exception:
                proc.kill()

        await run_fixed(
            "minimal",
            lambda root: {
                "processId": None,
                "rootUri": root,
                "capabilities": {
                    "textDocument": {"completion": {"contextSupport": True}}
                },
            },
        )
        await run_fixed(
            "gateway-like",
            lambda root: {
                "processId": None,
                "rootUri": root,
                "capabilities": {
                    "textDocument": {
                        "completion": {"contextSupport": True},
                        "synchronization": {"didSave": True},
                    },
                    "workspace": {
                        "workspaceFolders": True,
                        "configuration": True,
                    },
                },
                "workspaceFolders": [{"uri": root, "name": "project"}],
            },
        )

    asyncio.run(_all())
