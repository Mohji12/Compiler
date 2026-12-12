"""Public IntelliSense REST + WebSocket API (JWT or X-API-Key)."""

from __future__ import annotations

from fastapi import APIRouter, WebSocket

from app.api.v1.lsp import bridge_lsp_websocket
from app.core.deps import DbSession, PlatformAuth
from app.schemas.intellisense import (
    CompletionRequest,
    CompletionResponse,
    DefinitionRequest,
    DefinitionResponse,
    DiagnosticsRequest,
    DiagnosticsResponse,
    HoverRequest,
    HoverResponse,
    IntelliSenseTicketRequest,
    IntelliSenseTicketResponse,
    SignatureRequest,
    SignatureResponse,
)
from app.schemas.lsp import LspStatusResponse
from app.services import intellisense_service, lsp_service

router = APIRouter(prefix="/intellisense", tags=["intellisense"])


@router.get("/status", response_model=LspStatusResponse)
def status(_: PlatformAuth):
    return lsp_service.lsp_status()


@router.post("/ticket", response_model=IntelliSenseTicketResponse)
def create_ticket(
    payload: IntelliSenseTicketRequest,
    db: DbSession,
    principal: PlatformAuth,
):
    return intellisense_service.issue_api_ticket(
        db,
        user=principal.user,
        client=principal.client,
        project_id=payload.project_id,
    )


@router.post("/completions", response_model=CompletionResponse)
async def completions(
    payload: CompletionRequest,
    db: DbSession,
    principal: PlatformAuth,
):
    return await intellisense_service.completions(
        db,
        user=principal.user,
        client=principal.client,
        payload=payload.model_dump(),
    )


@router.post("/hover", response_model=HoverResponse)
async def hover(payload: HoverRequest, db: DbSession, principal: PlatformAuth):
    return await intellisense_service.hover(
        db,
        user=principal.user,
        client=principal.client,
        payload=payload.model_dump(),
    )


@router.post("/signature", response_model=SignatureResponse)
async def signature(payload: SignatureRequest, db: DbSession, principal: PlatformAuth):
    return await intellisense_service.signature_help(
        db,
        user=principal.user,
        client=principal.client,
        payload=payload.model_dump(),
    )


@router.post("/diagnostics", response_model=DiagnosticsResponse)
async def diagnostics(
    payload: DiagnosticsRequest,
    db: DbSession,
    principal: PlatformAuth,
):
    return await intellisense_service.diagnostics(
        db,
        user=principal.user,
        client=principal.client,
        payload=payload.model_dump(),
    )


@router.post("/definition", response_model=DefinitionResponse)
async def definition(
    payload: DefinitionRequest,
    db: DbSession,
    principal: PlatformAuth,
):
    return await intellisense_service.definition(
        db,
        user=principal.user,
        client=principal.client,
        payload=payload.model_dump(),
    )


@router.websocket("/ws")
async def intellisense_ws(websocket: WebSocket):
    """Real-time LSP bridge. Authenticate with a short-lived ticket from POST /ticket."""
    await bridge_lsp_websocket(websocket)
