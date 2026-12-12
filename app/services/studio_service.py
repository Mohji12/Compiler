"""Personal studio client helpers for authenticated IDE executions."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.base import utcnow
from app.db.models import (
    Client,
    ClientMember,
    ClientRole,
    ClientSubscription,
    SubscriptionPlan,
    User,
)
from app.services.usage_service import (
    record_execution_log,
    reserve_quota,
)


def ensure_studio_client(db: Session, user: User) -> Client:
    """Ensure the user has a personal studio client for quota-tracked IDE runs."""
    slug = f"studio-user-{user.id}"
    client = db.scalar(select(Client).where(Client.slug == slug))
    if client:
        return client

    client = Client(
        owner_user_id=user.id,
        name=f"{user.full_name or user.email} Studio",
        slug=slug,
        description="Auto-created personal studio client for IDE executions",
        is_active=True,
        daily_execution_limit=settings.default_daily_execution_limit,
        monthly_execution_limit=settings.default_monthly_execution_limit,
        rate_limit_per_minute=settings.default_rate_limit_per_minute,
    )
    db.add(client)
    db.flush()
    db.add(
        ClientMember(
            client_id=client.id,
            user_id=user.id,
            role=ClientRole.OWNER,
        )
    )
    free_plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.slug == "free"))
    if free_plan:
        db.add(
            ClientSubscription(
                client_id=client.id,
                plan_id=free_plan.id,
                status="active",
                starts_at=utcnow(),
            )
        )
    db.commit()
    db.refresh(client)
    return client


def begin_studio_execution(db: Session, user: User) -> Client:
    client = ensure_studio_client(db, user)
    if not client.is_active:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Studio client is inactive",
        )
    reserve_quota(db, client)
    return client


def finish_studio_execution(
    db: Session,
    *,
    client: Client,
    language_id: int,
    status_id: int | None,
    status_label: str | None,
    execution_time: float | None,
    memory_kb: int | None,
    success: bool,
    submission_id: str | None = None,
) -> None:
    record_execution_log(
        db,
        client_id=client.id,
        api_key_id=None,
        submission_id=submission_id,
        language_id=language_id,
        status_id=status_id,
        status_label=status_label,
        execution_time=execution_time,
        memory_kb=memory_kb,
        success=success,
    )
