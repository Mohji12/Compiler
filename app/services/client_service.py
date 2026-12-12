"""Client application management."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.base import utcnow
from app.db.models import (
    AuditLog,
    Client,
    ClientMember,
    ClientRole,
    ClientSubscription,
    SubscriptionPlan,
    User,
)
from app.logger import logger


class ClientServiceError(Exception):
    pass


class ClientConflictError(ClientServiceError):
    pass


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:120] or "client"


def create_client(
    db: Session,
    *,
    owner: User,
    name: str,
    description: str | None = None,
    slug: str | None = None,
) -> Client:
    base_slug = _slugify(slug or name)
    candidate = base_slug
    suffix = 1
    while db.scalar(select(Client.id).where(Client.slug == candidate)):
        candidate = f"{base_slug}-{suffix}"
        suffix += 1

    client = Client(
        owner_user_id=owner.id,
        name=name.strip(),
        slug=candidate,
        description=description,
        is_active=True,
        daily_execution_limit=settings.default_daily_execution_limit,
        monthly_execution_limit=settings.default_monthly_execution_limit,
        rate_limit_per_minute=settings.default_rate_limit_per_minute,
    )
    db.add(client)
    db.flush()

    membership = ClientMember(
        client_id=client.id,
        user_id=owner.id,
        role=ClientRole.OWNER,
    )
    db.add(membership)

    free_plan = db.scalar(
        select(SubscriptionPlan).where(SubscriptionPlan.slug == "free")
    )
    if free_plan:
        db.add(
            ClientSubscription(
                client_id=client.id,
                plan_id=free_plan.id,
                status="active",
                starts_at=utcnow(),
            )
        )

    db.add(
        AuditLog(
            actor_user_id=owner.id,
            client_id=client.id,
            action="client.created",
            resource_type="client",
            resource_id=str(client.id),
            details={"name": client.name, "slug": client.slug},
        )
    )
    db.commit()
    db.refresh(client)
    logger.info("Created client id=%s owner=%s", client.id, owner.id)
    return client


def list_user_clients(db: Session, user: User) -> list[Client]:
    if user.is_superuser:
        return list(db.scalars(select(Client).order_by(Client.id.desc())).all())

    return list(
        db.scalars(
            select(Client)
            .join(ClientMember, ClientMember.client_id == Client.id)
            .where(ClientMember.user_id == user.id)
            .order_by(Client.id.desc())
        ).all()
    )


def get_client_for_user(db: Session, user: User, client_id: int) -> Client | None:
    client = db.get(Client, client_id)
    if client is None:
        return None
    if user.is_superuser:
        return client
    membership = db.scalar(
        select(ClientMember).where(
            ClientMember.client_id == client_id,
            ClientMember.user_id == user.id,
        )
    )
    return client if membership else None
