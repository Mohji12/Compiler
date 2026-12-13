"""Authenticated Pyright language-server gateway (studio + shared WS bridge)."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.websockets import WebSocketState

from app.core.deps import DbSession, PlatformAuth
from app.logger import logger
from app.schemas.lsp import LspRefreshResponse, LspStatusResponse, LspTicketRequest, LspTicketResponse
from app.services import lsp_service

router = APIRouter(prefix="/lsp", tags=["lsp"])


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
) -> Any:
    """Answer Pyright server→client requests in the gateway so the LS never blocks.

    Browser is not required to round-trip these; returning the wrong shape (e.g.
    bare null for workspace/configuration) can stall completion indefinitely.
    """
    if method == "workspace/configuration":
        items = (params or {}).get("items") or []
        return [None] * len(items)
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
    Authenticate with a short-lived ticket (query param once).
    """
    await websocket.accept()
    ticket = websocket.query_params.get("ticket")
    if not ticket:
        await websocket.close(code=4401)
        return

    try:
        claim = lsp_service.consume_ticket(ticket)
    except Exception as exc:
        logger.warning("LSP ticket rejected: %s", exc)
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
    stdin_lock = asyncio.Lock()
    root_uri = session.workspace.as_uri()
    pending_started: dict[Any, float] = {}

    async def write_to_pyright(payload: dict[str, Any]) -> None:
        frame = lsp_service.encode_lsp_message(payload)
        async with stdin_lock:
            session.process.stdin.write(frame)
            await session.process.stdin.drain()

    async def pump_pyright_to_client() -> None:
        try:
            while True:
                try:
                    message = await reader.read_message()
                except Exception as exc:  # noqa: BLE001 — keep pump alive
                    logger.warning("lsp_gateway stdout parse error: %s", type(exc).__name__)
                    continue
                if message is None:
                    logger.info("lsp_gateway pyright stdout closed session=%s", session.session_id)
                    break
                if websocket.client_state != WebSocketState.CONNECTED:
                    break

                method = message.get("method")
                msg_id = message.get("id")
                is_server_request = (
                    isinstance(method, str)
                    and msg_id is not None
                    and "result" not in message
                    and "error" not in message
                )

                # Answer server requests in-process so Pyright cannot stall waiting
                # on the browser. Do not forward these to the client (avoids double replies).
                if is_server_request:
                    result = _gateway_handle_server_request(
                        method,
                        message.get("params"),
                        root_uri=root_uri,
                        project_id=session.project_id,
                    )
                    response = {"jsonrpc": "2.0", "id": msg_id, "result": result}
                    _diag("pyright->gateway(server-req)", message, handled="1")
                    try:
                        await write_to_pyright(response)
                        _diag("gateway->pyright(server-ack)", response)
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(
                            "lsp_gateway failed server-req ack method=%s: %s",
                            method,
                            type(exc).__name__,
                        )
                    continue

                # Client request responses / notifications
                if msg_id is not None and ("result" in message or "error" in message):
                    started = pending_started.pop(msg_id, None)
                    duration_ms = (
                        int((time.monotonic() - started) * 1000) if started is not None else None
                    )
                    _diag(
                        "pyright->client",
                        message,
                        duration_ms=duration_ms if duration_ms is not None else "-",
                    )
                else:
                    _diag("pyright->client", message)

                try:
                    await websocket.send_text(json.dumps(message, ensure_ascii=False))
                except Exception as exc:  # noqa: BLE001
                    logger.warning("lsp_gateway ws send failed: %s", type(exc).__name__)
                    break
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
                # Never forward raw analysis of user code; keep short operational crumbs.
                if text:
                    logger.info("pyright_stderr session=%s msg=%s", session.session_id, text[:240])
        except Exception:
            pass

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

            method = payload.get("method")
            msg_id = payload.get("id")

            # Client responses to (legacy) server requests — just forward.
            if method is None and msg_id is not None:
                _diag("client->pyright(ack)", payload)
                await write_to_pyright(payload)
                session.last_active = time.monotonic()
                continue

            if method == "initialize":
                params = payload.setdefault("params", {})
                params["rootUri"] = root_uri
                params["rootPath"] = str(session.workspace)
                params["workspaceFolders"] = [
                    {
                        "uri": root_uri,
                        "name": f"project-{session.project_id}",
                    }
                ]
                # Ensure configuration capability so we own the replies in-gateway.
                caps = params.setdefault("capabilities", {})
                workspace_caps = caps.setdefault("workspace", {})
                workspace_caps.setdefault("configuration", True)
                workspace_caps.setdefault("workspaceFolders", True)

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
                params["textDocument"]["uri"] = (session.workspace / "main.py").as_uri()

            if msg_id is not None and method:
                pending_started[msg_id] = time.monotonic()

            _diag("client->pyright", payload)
            await write_to_pyright(payload)
            session.last_active = time.monotonic()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("LSP websocket error: %s", type(exc).__name__)
    finally:
        out_task.cancel()
        err_task.cancel()
        await lsp_service.stop_session(session.session_id)
        if websocket.client_state == WebSocketState.CONNECTED:
            await websocket.close()


@router.websocket("/ws")
async def lsp_websocket(websocket: WebSocket):
    await bridge_lsp_websocket(websocket)
