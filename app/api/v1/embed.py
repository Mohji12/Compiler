"""Embed configuration management and short-lived session APIs."""

from __future__ import annotations

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import ApiKeyContext, CurrentUser, DbSession, require_client_role
from app.db.models.api_key import ApiKey
from app.db.models.client import Client, ClientRole
from app.schemas.developer import DeveloperExecuteResponse
from app.schemas.embed import (
    EmbedConfigCreate,
    EmbedConfigResponse,
    EmbedConfigUpdate,
    EmbedExecuteRequest,
    EmbedOriginCreate,
    EmbedOriginResponse,
    EmbedPublicConfig,
    EmbedSessionCreate,
    EmbedSessionResponse,
    EmbedSessionStatus,
)
from app.schemas.judge0 import Judge0Language
from app.services import embed_service
from app.services.developer_service import developer_execute
from app.services.execution_dispatch import list_languages_for_studio, list_runtime_profiles
from app.services.judge0_service import (
    ConnectionError,
    InvalidLanguageError,
    Judge0ServiceError,
    QueueLimitError,
    ServiceUnavailableError,
)
from app.logger import logger

router = APIRouter(prefix="/embed", tags=["embed"])


def _cfg_response(cfg) -> EmbedConfigResponse:
    return EmbedConfigResponse(
        id=cfg.id,
        public_id=cfg.public_id,
        client_id=cfg.client_id,
        name=cfg.name,
        is_active=cfg.is_active,
        title=cfg.title,
        theme=cfg.theme,
        accent_color=cfg.accent_color,
        logo_url=cfg.logo_url,
        default_language_id=cfg.default_language_id,
        default_runtime_id=cfg.default_runtime_id,
        default_source_code=cfg.default_source_code or "",
        allowed_language_ids=cfg.allowed_language_ids,
        session_ttl_seconds=cfg.session_ttl_seconds,
        enable_stdin=cfg.enable_stdin,
        enable_output=cfg.enable_output,
        enable_packages=cfg.enable_packages,
        enable_intellisense=cfg.enable_intellisense,
        enable_branding=cfg.enable_branding,
        read_only=cfg.read_only,
        show_run_button=cfg.show_run_button,
        editor_height_px=cfg.editor_height_px,
        font_size=cfg.font_size,
        daily_execution_limit=cfg.daily_execution_limit,
        origins=[EmbedOriginResponse.model_validate(o) for o in (cfg.origins or [])],
        created_at=cfg.created_at,
        updated_at=cfg.updated_at,
    )


# ---- Dashboard (JWT + client role) ----


@router.get("/clients/{client_id}/configurations", response_model=List[EmbedConfigResponse])
def list_configurations(
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    rows = embed_service.list_configs(db, client_id=client.id, user=current_user)
    return [_cfg_response(r) for r in rows]


@router.post(
    "/clients/{client_id}/configurations",
    response_model=EmbedConfigResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_configuration(
    payload: EmbedConfigCreate,
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    cfg = embed_service.create_config(
        db,
        client=client,
        user=current_user,
        payload=payload.model_dump(),
    )
    return _cfg_response(cfg)


@router.patch("/configurations/{config_id}", response_model=EmbedConfigResponse)
def update_configuration(
    config_id: int,
    payload: EmbedConfigUpdate,
    db: DbSession,
    current_user: CurrentUser,
):
    cfg = embed_service.update_config(
        db,
        user=current_user,
        config_id=config_id,
        fields=payload.model_dump(exclude_unset=True),
    )
    return _cfg_response(cfg)


@router.post(
    "/configurations/{config_id}/origins",
    response_model=EmbedOriginResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_origin(
    config_id: int,
    payload: EmbedOriginCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    return EmbedOriginResponse.model_validate(
        embed_service.add_origin(db, user=current_user, config_id=config_id, origin=payload.origin)
    )


@router.patch(
    "/configurations/{config_id}/origins/{origin_id}",
    response_model=EmbedOriginResponse,
)
def patch_origin(
    config_id: int,
    origin_id: int,
    is_active: bool,
    db: DbSession,
    current_user: CurrentUser,
):
    return EmbedOriginResponse.model_validate(
        embed_service.set_origin_active(
            db, user=current_user, config_id=config_id, origin_id=origin_id, is_active=is_active
        )
    )


# ---- Customer backend (X-API-Key) creates sessions ----


@router.post("/sessions", response_model=EmbedSessionResponse, status_code=status.HTTP_201_CREATED)
def create_embed_session(payload: EmbedSessionCreate, db: DbSession, context: ApiKeyContext):
    client, _api_key = context
    session, raw, cfg = embed_service.create_session(
        db,
        client=client,
        public_id=payload.public_id,
        origin=payload.origin,
        external_user_id=payload.external_user_id,
        ttl_seconds=payload.ttl_seconds,
    )
    ancestors = embed_service.frame_ancestors_for(cfg)
    return EmbedSessionResponse(
        session_token=raw,
        expires_at=session.expires_at,
        public_id=cfg.public_id,
        authorized_origin=session.authorized_origin,
        iframe_url=embed_service.iframe_url(cfg.public_id),
        frame_ancestors=ancestors,
    )


@router.get("/sessions/me", response_model=EmbedSessionStatus)
def session_status(
    db: DbSession,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
):
    if not x_embed_session:
        raise HTTPException(status_code=401, detail="Missing X-Embed-Session header")
    try:
        session = embed_service.resolve_session(db, x_embed_session)
    except HTTPException as exc:
        if exc.status_code == 401 and "revoked" in str(exc.detail).lower():
            return EmbedSessionStatus(active=False, revoked=True)
        if exc.status_code == 401:
            return EmbedSessionStatus(active=False, revoked=False)
        raise
    return EmbedSessionStatus(
        active=True,
        expires_at=session.expires_at,
        authorized_origin=session.authorized_origin,
        public_id=session.configuration.public_id,
        revoked=False,
    )


@router.post("/sessions/revoke", status_code=status.HTTP_204_NO_CONTENT)
def revoke_session(
    db: DbSession,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
):
    if not x_embed_session:
        raise HTTPException(status_code=401, detail="Missing X-Embed-Session header")
    session = embed_service.resolve_session(db, x_embed_session)
    embed_service.revoke_session(db, session=session)
    return Response(status_code=204)


@router.post("/sessions/refresh", response_model=EmbedSessionResponse)
def refresh_embed_session(
    db: DbSession,
    context: ApiKeyContext,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
):
    """Customer backend refreshes an active session (API key required; rotates token)."""
    if not x_embed_session:
        raise HTTPException(status_code=401, detail="Missing X-Embed-Session header")
    client, _api_key = context
    session = embed_service.resolve_session(db, x_embed_session)
    if session.client_id != client.id:
        raise HTTPException(status_code=403, detail="Session does not belong to this client")
    new_session, raw = embed_service.refresh_session(db, session=session)
    cfg = new_session.configuration
    return EmbedSessionResponse(
        session_token=raw,
        expires_at=new_session.expires_at,
        public_id=cfg.public_id,
        authorized_origin=new_session.authorized_origin,
        iframe_url=embed_service.iframe_url(cfg.public_id),
        frame_ancestors=embed_service.frame_ancestors_for(cfg),
    )


# ---- Widget runtime (session + Origin binding) ----


def _session_from_header(
    db: Session,
    x_embed_session: Optional[str],
    origin: Optional[str],
    *,
    require_origin: bool = True,
):
    if not x_embed_session:
        raise HTTPException(status_code=401, detail="Missing X-Embed-Session header")
    session = embed_service.resolve_session(db, x_embed_session)
    if require_origin:
        embed_service.assert_origin(session, origin)
    return session


@router.get("/widget/config", response_model=EmbedPublicConfig)
def widget_config(
    request: Request,
    db: DbSession,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
    origin: Annotated[Optional[str], Header()] = None,
):
    session = _session_from_header(db, x_embed_session, origin or request.headers.get("origin"))
    return EmbedPublicConfig.model_validate(embed_service.public_config_payload(session.configuration))


@router.get("/widget/csp")
def widget_csp_headers(
    request: Request,
    db: DbSession,
    response: Response,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
    origin: Annotated[Optional[str], Header()] = None,
):
    """
    Returns frame-ancestors for the active session so operators / edge can align CSP.
    Primary enforcement remains session+origin binding on APIs.
    """
    session = _session_from_header(db, x_embed_session, origin or request.headers.get("origin"))
    ancestors = embed_service.frame_ancestors_for(session.configuration)
    # Hint header for reverse proxies / docs — not a substitute for nginx config
    response.headers["X-Frame-Ancestors-Hint"] = " ".join(ancestors)
    return {"frame_ancestors": ancestors, "authorized_origin": session.authorized_origin}


@router.get("/widget/languages", response_model=List[Judge0Language])
async def widget_languages(
    request: Request,
    db: DbSession,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
    origin: Annotated[Optional[str], Header()] = None,
):
    session = _session_from_header(db, x_embed_session, origin or request.headers.get("origin"))
    from app.api.v1.developer import _maybe_await

    langs = await _maybe_await(list_languages_for_studio())
    allowed = session.configuration.allowed_language_ids
    if allowed:
        allowed_set = set(allowed)
        langs = [lang for lang in langs if getattr(lang, "id", None) in allowed_set]
    return langs


@router.get("/widget/runtimes")
async def widget_runtimes(
    request: Request,
    db: DbSession,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
    origin: Annotated[Optional[str], Header()] = None,
):
    session = _session_from_header(db, x_embed_session, origin or request.headers.get("origin"))
    from app.api.v1.developer import _maybe_await

    _ = session
    return await _maybe_await(list_runtime_profiles(db))


@router.post("/widget/intellisense/ticket")
def widget_intellisense_ticket(
    request: Request,
    db: DbSession,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
    origin: Annotated[Optional[str], Header()] = None,
):
    """
    Issue a short-lived LSP ticket for the embed session.
    Uses the client owner's first Python project as an isolated analysis workspace.
    """
    from app.db.models.packages import PythonProject
    from app.db.models.user import User
    from app.services import intellisense_service

    session = _session_from_header(db, x_embed_session, origin or request.headers.get("origin"))
    cfg = session.configuration
    if not cfg.enable_intellisense:
        raise HTTPException(status_code=403, detail="IntelliSense disabled for this embed")
    client = db.get(Client, session.client_id)
    if client is None or not client.is_active:
        raise HTTPException(status_code=403, detail="Client inactive")
    owner = db.get(User, client.owner_user_id)
    if owner is None:
        raise HTTPException(status_code=400, detail="Client owner missing")
    project = db.scalar(
        select(PythonProject)
        .where(PythonProject.owner_user_id == owner.id, PythonProject.is_active.is_(True))
        .order_by(PythonProject.id.asc())
        .limit(1)
    )
    if project is None:
        raise HTTPException(
            status_code=400,
            detail="Create at least one Python project on the developer account for embed IntelliSense",
        )
    return intellisense_service.issue_api_ticket(
        db,
        user=owner,
        client=client,
        project_id=project.id,
    )


@router.post("/widget/execute", response_model=DeveloperExecuteResponse)
async def widget_execute(
    payload: EmbedExecuteRequest,
    request: Request,
    db: DbSession,
    x_embed_session: Annotated[Optional[str], Header(alias="X-Embed-Session")] = None,
    origin: Annotated[Optional[str], Header()] = None,
):
    session = _session_from_header(db, x_embed_session, origin or request.headers.get("origin"))
    cfg = session.configuration
    if cfg.read_only or not cfg.show_run_button:
        raise HTTPException(status_code=403, detail="Execution disabled for this embed")
    allowed = cfg.allowed_language_ids
    if allowed and payload.language_id not in allowed:
        raise HTTPException(status_code=403, detail="Language not permitted for this embed")

    client = db.get(Client, session.client_id)
    if client is None or not client.is_active:
        raise HTTPException(status_code=403, detail="Client inactive")
    api_key = db.scalar(
        select(ApiKey).where(ApiKey.client_id == client.id, ApiKey.revoked_at.is_(None))
    )
    if api_key is None:
        raise HTTPException(
            status_code=400,
            detail="Client must have an API key for embed execution attribution",
        )

    try:
        return await developer_execute(
            db,
            client=client,
            api_key=api_key,
            language_id=payload.language_id,
            source_code=payload.source_code,
            stdin=payload.stdin or "",
            runtime_id=payload.runtime_id or cfg.default_runtime_id,
            project_id=None,
        )
    except InvalidLanguageError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except QueueLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except (ConnectionError, ServiceUnavailableError):
        raise HTTPException(status_code=503, detail="Execution engine unavailable")
    except Judge0ServiceError as exc:
        logger.warning("Embed execute error: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc))
