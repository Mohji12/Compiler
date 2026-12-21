"""Embed configuration and short-lived session management."""

from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any, Optional
from urllib.parse import urlparse

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.core.security import hash_api_key
from app.db.base import utcnow
from app.db.models.client import Client
from app.db.models.embed import EmbedAllowedOrigin, EmbedConfiguration, EmbedSession
from app.db.models.user import User
from app.logger import logger


def normalize_origin(raw: str) -> str:
    value = (raw or "").strip()
    if not value:
        raise ValueError("origin required")
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("origin scheme must be http or https")
    if not parsed.hostname:
        raise ValueError("origin hostname required")
    # Reject credentials and paths in origin
    if parsed.username or parsed.password or (parsed.path and parsed.path not in {"", "/"}):
        raise ValueError("origin must not include credentials or path")
    host = parsed.hostname.lower()
    port = parsed.port
    if port:
        return f"{parsed.scheme}://{host}:{port}"
    return f"{parsed.scheme}://{host}"


def is_localhost_origin(origin: str) -> bool:
    host = urlparse(origin).hostname or ""
    return host in {"localhost", "127.0.0.1", "::1"}


def _public_id() -> str:
    return f"emb_{secrets.token_urlsafe(12)}"


def _session_token() -> tuple[str, str, str]:
    raw = f"embsess_{secrets.token_urlsafe(32)}"
    return raw, raw[:16], hash_api_key(raw)


def get_owned_config(db: Session, *, user: User, config_id: int) -> EmbedConfiguration:
    cfg = db.scalar(
        select(EmbedConfiguration)
        .options(joinedload(EmbedConfiguration.origins))
        .where(EmbedConfiguration.id == config_id)
    )
    if cfg is None:
        raise HTTPException(status_code=404, detail="Embed configuration not found")
    client = db.get(Client, cfg.client_id)
    if client is None or (client.owner_user_id != user.id and not user.is_superuser):
        # Also allow client members who are admin/owner via membership — keep simple: owner or superuser
        if not user.is_superuser:
            raise HTTPException(status_code=404, detail="Embed configuration not found")
    return cfg


def list_configs(db: Session, *, client_id: int, user: User) -> list[EmbedConfiguration]:
    client = db.get(Client, client_id)
    if client is None or (client.owner_user_id != user.id and not user.is_superuser):
        raise HTTPException(status_code=404, detail="Client not found")
    return list(
        db.scalars(
            select(EmbedConfiguration)
            .options(joinedload(EmbedConfiguration.origins))
            .where(EmbedConfiguration.client_id == client_id)
            .order_by(EmbedConfiguration.id.desc())
        ).unique()
    )


def create_config(
    db: Session,
    *,
    client: Client,
    user: User,
    payload: dict[str, Any],
) -> EmbedConfiguration:
    origins_data = payload.pop("origins", []) or []
    cfg = EmbedConfiguration(
        client_id=client.id,
        public_id=_public_id(),
        created_by_user_id=user.id,
        **{k: v for k, v in payload.items() if hasattr(EmbedConfiguration, k)},
    )
    db.add(cfg)
    db.flush()
    for item in origins_data:
        origin = normalize_origin(item["origin"] if isinstance(item, dict) else item.origin)
        db.add(
            EmbedAllowedOrigin(
                configuration_id=cfg.id,
                origin=origin,
                is_localhost=is_localhost_origin(origin),
                is_active=True,
            )
        )
    db.commit()
    db.refresh(cfg)
    return get_owned_config(db, user=user, config_id=cfg.id)


def update_config(
    db: Session,
    *,
    user: User,
    config_id: int,
    fields: dict[str, Any],
) -> EmbedConfiguration:
    cfg = get_owned_config(db, user=user, config_id=config_id)
    for key, value in fields.items():
        if value is not None and hasattr(cfg, key):
            setattr(cfg, key, value)
    db.commit()
    return get_owned_config(db, user=user, config_id=cfg.id)


def add_origin(db: Session, *, user: User, config_id: int, origin: str) -> EmbedAllowedOrigin:
    cfg = get_owned_config(db, user=user, config_id=config_id)
    normalized = normalize_origin(origin)
    existing = next((o for o in cfg.origins if o.origin == normalized), None)
    if existing:
        existing.is_active = True
        db.commit()
        db.refresh(existing)
        return existing
    row = EmbedAllowedOrigin(
        configuration_id=cfg.id,
        origin=normalized,
        is_localhost=is_localhost_origin(normalized),
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def set_origin_active(
    db: Session, *, user: User, config_id: int, origin_id: int, is_active: bool
) -> EmbedAllowedOrigin:
    cfg = get_owned_config(db, user=user, config_id=config_id)
    row = next((o for o in cfg.origins if o.id == origin_id), None)
    if row is None:
        raise HTTPException(status_code=404, detail="Origin not found")
    row.is_active = is_active
    db.commit()
    db.refresh(row)
    return row


def create_session(
    db: Session,
    *,
    client: Client,
    public_id: str,
    origin: str,
    external_user_id: Optional[str] = None,
    ttl_seconds: Optional[int] = None,
) -> tuple[EmbedSession, str, EmbedConfiguration]:
    normalized = normalize_origin(origin)
    cfg = db.scalar(
        select(EmbedConfiguration)
        .options(joinedload(EmbedConfiguration.origins))
        .where(
            EmbedConfiguration.public_id == public_id,
            EmbedConfiguration.client_id == client.id,
        )
    )
    if cfg is None or not cfg.is_active:
        raise HTTPException(status_code=404, detail="Embed configuration not found or inactive")

    allowed = {
        o.origin for o in cfg.origins if o.is_active
    }
    if normalized not in allowed:
        logger.warning("Embed session rejected: origin not allowlisted")
        raise HTTPException(status_code=403, detail="Origin is not authorized for this embed")

    ttl = ttl_seconds or cfg.session_ttl_seconds or 900
    ttl = max(60, min(int(ttl), 86400))
    raw, prefix, token_hash = _session_token()
    session = EmbedSession(
        configuration_id=cfg.id,
        client_id=client.id,
        token_hash=token_hash,
        token_prefix=prefix,
        authorized_origin=normalized,
        external_user_id=external_user_id,
        expires_at=utcnow() + timedelta(seconds=ttl),
        permissions={
            "run": bool(cfg.show_run_button) and not cfg.read_only,
            "packages": bool(cfg.enable_packages),
            "intellisense": bool(cfg.enable_intellisense),
        },
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session, raw, cfg


def resolve_session(db: Session, raw_token: str) -> EmbedSession:
    if not raw_token:
        raise HTTPException(status_code=401, detail="Missing embed session token")
    token_hash = hash_api_key(raw_token)
    session = db.scalar(
        select(EmbedSession)
        .options(
            joinedload(EmbedSession.configuration).joinedload(EmbedConfiguration.origins),
        )
        .where(EmbedSession.token_hash == token_hash)
    )
    if session is None:
        raise HTTPException(status_code=401, detail="Invalid embed session")
    if session.is_revoked:
        raise HTTPException(status_code=401, detail="Embed session has been revoked")
    if session.is_expired:
        raise HTTPException(status_code=401, detail="Embed session has expired")
    if not session.configuration or not session.configuration.is_active:
        raise HTTPException(status_code=403, detail="Embed configuration inactive")
    session.last_seen_at = utcnow()
    db.commit()
    return session


def studio_origins() -> set[str]:
    """Origins that host the embed SPA (widget fetch Origin is studio, not parent)."""
    origins: set[str] = set()
    base = (settings.public_base_url or "").strip()
    if base:
        try:
            origins.add(normalize_origin(base))
        except ValueError:
            pass
    # Local / compose defaults for development
    for candidate in (
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ):
        origins.add(candidate)
    return origins


def assert_origin(session: EmbedSession, request_origin: Optional[str]) -> None:
    """
    Bind widget API calls to the embed session without trusting Origin as authentication.

    Auth is the short-lived session token. Origin checks reject cross-site callers that
    are neither the authorized parent nor the studio embed SPA itself.
    """
    if not request_origin:
        # Same-origin browser navigations / some clients omit Origin; token still required.
        return
    try:
        normalized = normalize_origin(request_origin)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if normalized == session.authorized_origin:
        return
    if normalized in studio_origins():
        return
    raise HTTPException(status_code=403, detail="Origin does not match embed session")


def refresh_session(
    db: Session,
    *,
    session: EmbedSession,
    ttl_seconds: Optional[int] = None,
) -> tuple[EmbedSession, str]:
    """Issue a rotated token for an active session (same origin / config binding)."""
    if session.is_revoked or session.is_expired:
        raise HTTPException(status_code=401, detail="Cannot refresh inactive session")
    cfg = session.configuration
    ttl = ttl_seconds or cfg.session_ttl_seconds or 900
    ttl = max(60, min(int(ttl), 86400))
    raw, prefix, token_hash = _session_token()
    session.revoked_at = utcnow()
    db.add(session)
    new_session = EmbedSession(
        configuration_id=cfg.id,
        client_id=session.client_id,
        token_hash=token_hash,
        token_prefix=prefix,
        authorized_origin=session.authorized_origin,
        external_user_id=session.external_user_id,
        expires_at=utcnow() + timedelta(seconds=ttl),
        permissions=dict(session.permissions or {}),
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    return new_session, raw


def revoke_session(db: Session, *, session: EmbedSession) -> None:
    session.revoked_at = utcnow()
    db.commit()


def iframe_url(public_id: str) -> str:
    base = settings.public_base_url.rstrip("/")
    return f"{base}/embed/{public_id}"


def public_config_payload(cfg: EmbedConfiguration) -> dict[str, Any]:
    return {
        "public_id": cfg.public_id,
        "title": cfg.title,
        "theme": cfg.theme,
        "accent_color": cfg.accent_color,
        "logo_url": cfg.logo_url,
        "default_language_id": cfg.default_language_id,
        "default_runtime_id": cfg.default_runtime_id,
        "default_source_code": cfg.default_source_code or "",
        "allowed_language_ids": cfg.allowed_language_ids,
        "enable_stdin": cfg.enable_stdin,
        "enable_output": cfg.enable_output,
        "enable_packages": cfg.enable_packages,
        "enable_intellisense": cfg.enable_intellisense,
        "enable_branding": cfg.enable_branding,
        "read_only": cfg.read_only,
        "show_run_button": cfg.show_run_button,
        "editor_height_px": cfg.editor_height_px,
        "font_size": cfg.font_size,
    }


def frame_ancestors_for(cfg: EmbedConfiguration) -> list[str]:
    return sorted({o.origin for o in cfg.origins if o.is_active} | {"'self'"})
