"""Authenticated Pyright language-server gateway (studio + shared WS bridge)."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.websockets import WebSocketState

from app.core.deps import DbSession, PlatformAuth
from app.logger import logger
from app.schemas.lsp import LspRefreshResponse, LspStatusResponse, LspTicketRequest, LspTicketResponse
from app.services import lsp_service

router = APIRouter(prefix="/lsp", tags=["lsp"])

# Cap buffered notifications so a slow browser cannot stall the stdout pump.
_OUTBOUND_QUEUE_MAX = 256


@router.get("/status", response_model=LspStatusResponse)
def status(_: PlatformAuth):
    return lsp_service.lsp_status()


@router.post("/ticket", response_model=LspTicketResponse)
def create_ticket(payload: LspTicketRequest, db: DbSession, principal: PlatformAuth):
    return lsp_service.issue_ticket(db, user=principal.user, project_id=payload.project_id)


@router.post("/projects/{project_id}/refresh", response_model=LspRefreshResponse)
def refresh_analysis_env(project_id: int, db: DbSession, principal: PlatformAuth):
    return lsp_service.refresh_project_packages(
        db, user=principal.user, project_id=project_id
    )


def _gateway_handle_server_request(
    method: str,
    params: Any,
    *,
    root_uri: str,
    project_id: int,
    extra_paths: list[str] | None = None,
    python_path: str | None = None,
) -> Any:
    """Answer Pyright server→client requests in the gateway so the LS never blocks."""
    if method == "workspace/configuration":
        items = (params or {}).get("items") or []
        # Returning null/{} for python.analysis.extraPaths overrides pyrightconfig
        # with an empty search path — numpy/pandas then complete in ~1ms with 0 items.
        return [
            lsp_service.configuration_item_result(
                item if isinstance(item, dict) else {},
                extra_paths=extra_paths or [],
                python_path=python_path,
            )
            for item in items
        ]
    if method == "workspace/workspaceFolders":
        return [{"uri": root_uri, "name": f"project-{project_id}"}]
    if method in {"window/workDoneProgress/create", "client/registerCapability"}:
        return None
    return None


def _diag(direction: str, message: dict[str, Any], **extra: Any) -> None:
    """Sanitized LSP diagnostics — never logs tickets, JWTs, or source text."""
    method = message.get("method")
    msg_id = message.get("id")
    has_result = "result" in message
    has_error = "error" in message
    item_count = None
    if has_result and method is None:
        result = message.get("result")
        if isinstance(result, list):
            item_count = len(result)
        elif isinstance(result, dict) and isinstance(result.get("items"), list):
            item_count = len(result["items"])
    logger.info(
        "lsp_gateway dir=%s method=%s id=%s result=%s error=%s items=%s %s",
        direction,
        method or "-",
        msg_id if msg_id is not None else "-",
        has_result,
        has_error,
        item_count if item_count is not None else "-",
        " ".join(f"{k}={v}" for k, v in extra.items()),
    )


async def bridge_lsp_websocket(websocket: WebSocket) -> None:
    """
    Bridge browser LSP JSON messages to a local pyright-langserver --stdio process.

    Deadlock-avoidance rules (confirmed against EC2 + local A/B tests):
    1. Stdout reader must NEVER await stdin drain (use stdin writer queue).
    2. Stdout reader must NEVER block forever on websocket send (use outbound queue;
       drop notifications when the browser is slow — always deliver id-bearing replies).
    """
    await websocket.accept()
    ticket = websocket.query_params.get("ticket")
    if not ticket:
        await websocket.close(code=4401)
        return

    try:
        claim = lsp_service.consume_ticket(ticket)
    except Exception as exc:
        logger.warning("LSP ticket rejected: %s", type(exc).__name__)
        await websocket.send_json(
            {"jsonrpc": "2.0", "error": {"code": -32000, "message": "Unauthorized"}}
        )
        await websocket.close(code=4401)
        return

    try:
        session = await lsp_service.start_session(
            user_id=claim.user_id,
            project_id=claim.project_id,
        )
    except Exception as exc:
        await websocket.send_json(
            {"jsonrpc": "2.0", "error": {"code": -32001, "message": str(exc)}}
        )
        await websocket.close(code=1013)
        return

    assert session.process.stdin and session.process.stdout
    reader = lsp_service.LspFrameReader(session.process.stdout)
    workspace = session.workspace.resolve()
    root_uri = workspace.as_uri()
    document_uri = (workspace / "main.py").as_uri()
    extra_paths = lsp_service.extra_paths_for_workspace(workspace)
    python_path = None
    logger.info(
        "lsp_gateway bind session=%s cwd=%s rootUri=%s documentUri=%s extraPaths=%s",
        session.session_id,
        workspace,
        root_uri,
        document_uri,
        extra_paths,
    )
    pending_started: dict[Any, float] = {}
    stdin_queue: asyncio.Queue[Optional[dict[str, Any]]] = asyncio.Queue()
    outbound_queue: asyncio.Queue[Optional[dict[str, Any]]] = asyncio.Queue(
        maxsize=_OUTBOUND_QUEUE_MAX
    )
    writer_alive = True

    async def enqueue_to_pyright(payload: dict[str, Any], *, direction: str) -> None:
        _diag(direction, payload, queued="1")
        await stdin_queue.put(payload)

    async def stdin_writer() -> None:
        nonlocal writer_alive
        try:
            while True:
                payload = await stdin_queue.get()
                if payload is None:
                    return
                frame = lsp_service.encode_lsp_message(payload)
                try:
                    session.process.stdin.write(frame)
                    await session.process.stdin.drain()
                    _diag(
                        "gateway->pyright(write-ok)",
                        payload,
                        bytes=len(frame),
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "lsp_gateway stdin write failed method=%s id=%s err=%s",
                        payload.get("method") or "-",
                        payload.get("id") if payload.get("id") is not None else "-",
                        type(exc).__name__,
                    )
                    return
                finally:
                    stdin_queue.task_done()
        finally:
            writer_alive = False

    async def ws_sender() -> None:
        """Sole websocket sender — keeps the stdout pump off the WS backpressure path."""
        try:
            while True:
                message = await outbound_queue.get()
                if message is None:
                    return
                if websocket.client_state != WebSocketState.CONNECTED:
                    return
                try:
                    await websocket.send_text(json.dumps(message, ensure_ascii=False))
                    if message.get("id") is not None:
                        _diag("gateway->browser(send-ok)", message, ws="1")
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "lsp_gateway ws send failed: %s",
                        type(exc).__name__,
                    )
                    return
                finally:
                    outbound_queue.task_done()
        except Exception as exc:
            logger.warning("lsp_gateway ws sender ended: %s", type(exc).__name__)

    async def pump_pyright_to_client() -> None:
        try:
            while True:
                try:
                    message = await reader.read_message()
                except Exception as exc:  # noqa: BLE001 — keep pump alive
                    logger.warning(
                        "lsp_gateway stdout parse error: %s",
                        type(exc).__name__,
                    )
                    continue
                if message is None:
                    logger.info(
                        "lsp_gateway pyright stdout closed session=%s",
                        session.session_id,
                    )
                    break

                method = message.get("method")
                msg_id = message.get("id")
                is_server_request = (
                    isinstance(method, str)
                    and msg_id is not None
                    and "result" not in message
                    and "error" not in message
                )

                if is_server_request:
                    result = _gateway_handle_server_request(
                        method,
                        message.get("params"),
                        root_uri=root_uri,
                        project_id=session.project_id,
                        extra_paths=extra_paths,
                        python_path=python_path,
                    )
                    response = {"jsonrpc": "2.0", "id": msg_id, "result": result}
                    _diag("pyright->gateway(server-req)", message, handled="1")
                    await enqueue_to_pyright(
                        response, direction="gateway->pyright(server-ack)"
                    )
                    continue

                is_client_reply = msg_id is not None and (
                    "result" in message or "error" in message
                )
                if is_client_reply:
                    started = pending_started.pop(msg_id, None)
                    duration_ms = (
                        int((time.monotonic() - started) * 1000)
                        if started is not None
                        else None
                    )
                    _diag(
                        "pyright->client",
                        message,
                        duration_ms=duration_ms if duration_ms is not None else "-",
                    )
                    # Must deliver completion/hover/etc. — await queue put (may wait briefly).
                    await outbound_queue.put(message)
                else:
                    _diag("pyright->client", message)
                    try:
                        outbound_queue.put_nowait(message)
                    except asyncio.QueueFull:
                        _diag(
                            "gateway->browser(drop-notify)",
                            message,
                            reason="outbound_full",
                        )

                session.last_active = time.monotonic()
        except Exception as exc:
            logger.warning("lsp_gateway stdout pump ended: %s", type(exc).__name__)

    async def pump_stderr() -> None:
        assert session.process.stderr
        try:
            while True:
                line = await session.process.stderr.readline()
                if not line:
                    break
                text = line.decode("utf-8", errors="ignore").rstrip()
                if text:
                    logger.info(
                        "pyright_stderr session=%s msg=%s",
                        session.session_id,
                        text[:240],
                    )
        except Exception:
            pass

    writer_task = asyncio.create_task(stdin_writer())
    sender_task = asyncio.create_task(ws_sender())
    out_task = asyncio.create_task(pump_pyright_to_client())
    err_task = asyncio.create_task(pump_stderr())

    await websocket.send_json(
        {
            "jsonrpc": "2.0",
            "method": "$/btccode/session",
            "params": {
                "session_id": session.session_id,
                "project_id": session.project_id,
                "workspace": str(session.workspace),
                "rootUri": root_uri,
                "documentUri": document_uri,
                "extraPaths": extra_paths,
            },
        }
    )

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                payload: dict[str, Any] = json.loads(raw)
            except json.JSONDecodeError:
                logger.warning("lsp_gateway invalid json from client")
                continue

            if not writer_alive:
                logger.warning("lsp_gateway stdin writer dead; dropping client message")
                break

            method = payload.get("method")
            msg_id = payload.get("id")

            if method is None and msg_id is not None:
                await enqueue_to_pyright(payload, direction="client->pyright(ack)")
                session.last_active = time.monotonic()
                continue

            if method == "initialize":
                params = payload.setdefault("params", {})
                # Match the working standalone diagnostic (rootUri + textDocument caps).
                # Advertising workspaceFolders stalls Pyright after didOpen on this
                # bridge (initialize succeeds; no further stdout / completion timeout).
                # Confirmed by scripts/_probe_init_bisect.py: folders=TIMEOUT, config=OK.
                params["rootUri"] = root_uri
                # POSIX path string matches subprocess cwd. Omitting this on Linux
                # let Pyright fall back to a "default workspace" (often /app or the
                # analysis venv) → "No source files found".
                params["rootPath"] = str(workspace)
                params.pop("workspaceFolders", None)
                caps = params.setdefault("capabilities", {})
                workspace_caps = caps.setdefault("workspace", {})
                workspace_caps.pop("workspaceFolders", None)
                workspace_caps.pop("configuration", None)
                if not workspace_caps:
                    caps.pop("workspace", None)
                opts = params.get("initializationOptions")
                if not isinstance(opts, dict):
                    opts = {}
                opts.pop("pythonPath", None)
                opts.pop("venvPath", None)
                opts.pop("venv", None)
                # extraPaths belong in pyrightconfig.json. Repeating them here plus
                # autoSearchPaths caused Pyright to treat site-packages as a workspace.
                opts.pop("extraPaths", None)
                opts["autoSearchPaths"] = False
                params["initializationOptions"] = opts

            if method == "textDocument/didChange":
                changes = payload.get("params", {}).get("contentChanges") or []
                if changes and "text" in changes[-1]:
                    text = changes[-1]["text"]
                    if len(text.encode("utf-8")) <= lsp_service.MAX_DOCUMENT_BYTES:
                        (session.workspace / "main.py").write_text(text, encoding="utf-8")

            if method == "textDocument/didOpen":
                doc = payload.get("params", {}).get("textDocument") or {}
                text = doc.get("text")
                if (
                    isinstance(text, str)
                    and len(text.encode("utf-8")) <= lsp_service.MAX_DOCUMENT_BYTES
                ):
                    (session.workspace / "main.py").write_text(text, encoding="utf-8")

            params = payload.get("params")
            if isinstance(params, dict) and isinstance(params.get("textDocument"), dict):
                params["textDocument"]["uri"] = document_uri

            if msg_id is not None and method:
                pending_started[msg_id] = time.monotonic()

            await enqueue_to_pyright(payload, direction="client->pyright")
            session.last_active = time.monotonic()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("LSP websocket error: %s", type(exc).__name__)
    finally:
        await stdin_queue.put(None)
        await outbound_queue.put(None)
        for task in (writer_task, sender_task, out_task, err_task):
            task.cancel()
        await asyncio.gather(
            writer_task, sender_task, out_task, err_task, return_exceptions=True
        )
        await lsp_service.stop_session(session.session_id)
        if websocket.client_state == WebSocketState.CONNECTED:
            await websocket.close()


@router.websocket("/ws")
async def lsp_websocket(websocket: WebSocket):
    await bridge_lsp_websocket(websocket)
