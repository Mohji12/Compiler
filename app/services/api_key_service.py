"""Client API key lifecycle management."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import generate_api_key
from app.db.base import utcnow
from app.db.models import ApiKey, AuditLog, Client, User
from app.logger import logger


class ApiKeyServiceError(Exception):
    pass


class ApiKeyNotFoundError(ApiKeyServiceError):
    pass


def create_api_key(
    db: Session,
    *,
    client: Client,
    user: User,
    name: str,
    expires_at: datetime | None = None,
) -> tuple[ApiKey, str]:
    raw_key, key_prefix, key_hash = generate_api_key()
    api_key = ApiKey(
        client_id=client.id,
        name=name.strip(),
        key_prefix=key_prefix,
        key_hash=key_hash,
        expires_at=expires_at,
        created_by_user_id=user.id,
    )
    db.add(api_key)
    db.flush()
    db.add(
        AuditLog(
            actor_user_id=user.id,
            client_id=client.id,
            action="api_key.created",
            resource_type="api_key",
            resource_id=str(api_key.id),
            details={"name": api_key.name, "key_prefix": api_key.key_prefix},
        )
    )
    db.commit()
    db.refresh(api_key)
    logger.info("Created API key id=%s client=%s", api_key.id, client.id)
    return api_key, raw_key


def list_api_keys(db: Session, client_id: int) -> list[ApiKey]:
    return list(
        db.scalars(
            select(ApiKey)
            .where(ApiKey.client_id == client_id)
            .order_by(ApiKey.id.desc())
        ).all()
    )


def get_api_key(db: Session, client_id: int, api_key_id: int) -> ApiKey:
    api_key = db.scalar(
        select(ApiKey).where(
            ApiKey.id == api_key_id,
            ApiKey.client_id == client_id,
        )
    )
    if api_key is None:
        raise ApiKeyNotFoundError("API key not found")
    return api_key


def revoke_api_key(
    db: Session,
    *,
    client: Client,
    user: User,
    api_key_id: int,
) -> ApiKey:
    api_key = get_api_key(db, client.id, api_key_id)
    if api_key.revoked_at is None:
        api_key.revoked_at = utcnow()
        db.add(api_key)
        db.add(
            AuditLog(
                actor_user_id=user.id,
                client_id=client.id,
                action="api_key.revoked",
                resource_type="api_key",
                resource_id=str(api_key.id),
                details={"key_prefix": api_key.key_prefix},
            )
        )
        db.commit()
        db.refresh(api_key)
    return api_key


def rotate_api_key(
    db: Session,
    *,
    client: Client,
    user: User,
    api_key_id: int,
    name: str | None = None,
    expires_at: datetime | None = None,
) -> tuple[ApiKey, str]:
    old_key = revoke_api_key(db, client=client, user=user, api_key_id=api_key_id)
    new_key, raw = create_api_key(
        db,
        client=client,
        user=user,
        name=name or f"{old_key.name} (rotated)",
        expires_at=expires_at if expires_at is not None else old_key.expires_at,
    )
    db.add(
        AuditLog(
            actor_user_id=user.id,
            client_id=client.id,
            action="api_key.rotated",
            resource_type="api_key",
            resource_id=str(new_key.id),
            details={
                "old_api_key_id": old_key.id,
                "new_api_key_id": new_key.id,
                "key_prefix": new_key.key_prefix,
            },
        )
    )
    db.commit()
    return new_key, raw


def touch_api_key_last_used(db: Session, api_key: ApiKey) -> None:
    api_key.last_used_at = utcnow()
    db.add(api_key)
    db.commit()
