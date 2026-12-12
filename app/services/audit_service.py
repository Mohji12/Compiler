"""Audit log helpers for sensitive platform actions."""

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def write_audit(
    db: Session,
    *,
    action: str,
    actor_user_id: Optional[int] = None,
    client_id: Optional[int] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    commit: bool = True,
) -> AuditLog:
    # Never persist secrets.
    safe_details = None
    if details:
        blocked = {"password", "password_hash", "api_key", "key_hash", "token", "secret"}
        safe_details = {
            key: value
            for key, value in details.items()
            if key.lower() not in blocked
        }

    entry = AuditLog(
        actor_user_id=actor_user_id,
        client_id=client_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=safe_details,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    else:
        db.flush()
    return entry
