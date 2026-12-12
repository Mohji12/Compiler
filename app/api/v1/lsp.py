"""Authenticated Pyright language-server gateway (studio + shared WS bridge)."""

from __future__ import annotations

import asyncio
import json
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

    async def pump_pyright_to_client():
        try:
            while True:
                message = await reader.read_message()
                if message is None:
                    break
                if websocket.client_state != WebSocketState.CONNECTED:
                    break
                await websocket.send_text(json.dumps(message))
                session.last_active = asyncio.get_event_loop().time()
        except Exception as exc:
            logger.debug("LSP stdout pump ended: %s", exc)

    async def pump_stderr():
        assert session.process.stderr
        try:
            while True:
                line = await session.process.stderr.readline()
                if not line:
                    break
                logger.debug("pyright: %s", line.decode("utf-8", errors="ignore").rstrip())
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
                "rootUri": session.workspace.as_uri(),
            },
        }
    )

    try:
        while True:
            raw = await websocket.receive_text()
            payload: dict[str, Any] = json.loads(raw)
            if payload.get("method") == "initialize":
                params = payload.setdefault("params", {})
                params["rootUri"] = session.workspace.as_uri()
                params["rootPath"] = str(session.workspace)
                params["workspaceFolders"] = [
                    {
                        "uri": session.workspace.as_uri(),
                        "name": f"project-{session.project_id}",
                    }
                ]
            if payload.get("method") == "textDocument/didChange":
                changes = payload.get("params", {}).get("contentChanges") or []
                if changes and "text" in changes[-1]:
                    text = changes[-1]["text"]
                    if len(text.encode("utf-8")) <= lsp_service.MAX_DOCUMENT_BYTES:
                        (session.workspace / "main.py").write_text(text, encoding="utf-8")
            if payload.get("method") == "textDocument/didOpen":
                doc = payload.get("params", {}).get("textDocument") or {}
                text = doc.get("text")
                if (
                    isinstance(text, str)
                    and len(text.encode("utf-8")) <= lsp_service.MAX_DOCUMENT_BYTES
                ):
                    (session.workspace / "main.py").write_text(text, encoding="utf-8")
                if "textDocument" in payload.get("params", {}):
                    payload["params"]["textDocument"]["uri"] = (
                        session.workspace / "main.py"
                    ).as_uri()

            params = payload.get("params") or {}
            if isinstance(params.get("textDocument"), dict):
                params["textDocument"]["uri"] = (session.workspace / "main.py").as_uri()

            frame = lsp_service.encode_lsp_message(payload)
            session.process.stdin.write(frame)
            await session.process.stdin.drain()
            session.last_active = asyncio.get_event_loop().time()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("LSP websocket error: %s", exc)
    finally:
        out_task.cancel()
        err_task.cancel()
        await lsp_service.stop_session(session.session_id)
        if websocket.client_state == WebSocketState.CONNECTED:
            await websocket.close()


@router.websocket("/ws")
async def lsp_websocket(websocket: WebSocket):
    await bridge_lsp_websocket(websocket)
