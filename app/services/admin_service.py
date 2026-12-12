"""Super Admin platform management services."""

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.db.models import (
    ApiKey,
    Client,
    ClientSubscription,
    ExecutionLog,
    SubscriptionPlan,
    User,
)
from app.db.session import engine
from app.services.audit_service import write_audit
from app.services.judge0_service import Judge0Service


def admin_overview(db: Session) -> dict:
    total_developers = db.scalar(
        select(func.count(User.id)).where(User.is_superuser.is_(False))
    ) or 0
    active_developers = db.scalar(
        select(func.count(User.id)).where(
            User.is_superuser.is_(False),
            User.is_active.is_(True),
        )
    ) or 0
    suspended_developers = int(total_developers) - int(active_developers)

    total_applications = db.scalar(select(func.count(Client.id))) or 0
    active_applications = db.scalar(
        select(func.count(Client.id)).where(Client.is_active.is_(True))
    ) or 0

    api_keys = list(db.scalars(select(ApiKey)).all())
    total_api_keys = len(api_keys)
    active_api_keys = sum(1 for key in api_keys if key.is_active)
    revoked_api_keys = sum(1 for key in api_keys if key.is_revoked)

    since = utcnow() - timedelta(days=30)
    stats = db.execute(
        select(
            func.count(ExecutionLog.id),
            func.sum(case((ExecutionLog.success.is_(True), 1), else_=0)),
        ).where(ExecutionLog.requested_at >= since)
    ).one()
    total_executions = int(stats[0] or 0)
    successful = int(stats[1] or 0)
    failed = max(total_executions - successful, 0)
    success_rate = round((successful / total_executions) * 100, 2) if total_executions else 0.0

    return {
        "total_developers": int(total_developers),
        "active_developers": int(active_developers),
        "suspended_developers": suspended_developers,
        "total_applications": int(total_applications),
        "active_applications": int(active_applications),
        "total_api_keys": total_api_keys,
        "active_api_keys": active_api_keys,
        "revoked_api_keys": revoked_api_keys,
        "total_executions": total_executions,
        "successful_executions": successful,
        "failed_executions": failed,
        "success_rate": success_rate,
        "health": _sync_health_placeholder(),
    }


async def admin_infrastructure() -> dict:
    backend = "healthy"
    judge0 = "unhealthy"
    database = "unhealthy"
    workers = "unknown"
    details: dict = {}

    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        database = "healthy"
    except Exception as exc:
        details["database_error"] = str(exc.__class__.__name__)

    try:
        service = Judge0Service()
        try:
            ok = await service.check_health()
            judge0 = "healthy" if ok else "unhealthy"
            try:
                import httpx
                from app.config import settings

                headers = {}
                if settings.judge0_api_key:
                    headers["X-Auth-Token"] = settings.judge0_api_key
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(
                        f"{settings.judge0_url.rstrip('/')}/workers",
                        headers=headers,
                    )
                    if response.status_code == 200:
                        workers_payload = response.json()
                        details["workers"] = workers_payload
                        if isinstance(workers_payload, list) and workers_payload:
                            available = sum(int(item.get("available", 0)) for item in workers_payload)
                            workers = "healthy" if available > 0 else "degraded"
                        else:
                            workers = "unknown"
                    else:
                        workers = "unavailable"
                        details["workers_status_code"] = response.status_code
            except Exception as worker_exc:
                workers = "unavailable"
                details["workers_error"] = worker_exc.__class__.__name__
        finally:
            await service.close()
    except Exception as exc:
        judge0 = "unhealthy"
        details["judge0_error"] = exc.__class__.__name__

    return {
        "backend": backend,
        "judge0": judge0,
        "database": database,
        "workers": workers,
        "details": details,
    }


def _sync_health_placeholder() -> dict:
    return {
        "backend": "healthy",
        "judge0": "unknown",
        "database": "unknown",
        "workers": "unknown",
    }


def list_developers(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    is_active: bool | None = None,
) -> dict:
    query = select(User).where(User.is_superuser.is_(False))
    count_query = select(func.count(User.id)).where(User.is_superuser.is_(False))

    if search:
        like = f"%{search}%"
        query = query.where(or_(User.email.like(like), User.full_name.like(like)))
        count_query = count_query.where(
            or_(User.email.like(like), User.full_name.like(like))
        )
    if is_active is not None:
        query = query.where(User.is_active.is_(is_active))
        count_query = count_query.where(User.is_active.is_(is_active))

    total = int(db.scalar(count_query) or 0)
    users = db.scalars(
        query.order_by(User.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()

    since = utcnow() - timedelta(days=30)
    items = []
    for user in users:
        apps = int(
            db.scalar(select(func.count(Client.id)).where(Client.owner_user_id == user.id))
            or 0
        )
        client_ids = list(
            db.scalars(select(Client.id).where(Client.owner_user_id == user.id)).all()
        )
        executions = 0
        if client_ids:
            executions = int(
                db.scalar(
                    select(func.count(ExecutionLog.id)).where(
                        ExecutionLog.client_id.in_(client_ids),
                        ExecutionLog.requested_at >= since,
                    )
                )
                or 0
            )
        plan_name = None
        if client_ids:
            plan_name = db.scalar(
                select(SubscriptionPlan.name)
                .join(ClientSubscription, ClientSubscription.plan_id == SubscriptionPlan.id)
                .where(
                    ClientSubscription.client_id.in_(client_ids),
                    ClientSubscription.status == "active",
                )
                .order_by(ClientSubscription.id.desc())
                .limit(1)
            )
        items.append(
            {
                "id": user.id,
                "email": user.email,
                "full_name": user.full_name,
                "is_active": user.is_active,
                "is_superuser": user.is_superuser,
                "created_at": user.created_at,
                "applications_count": apps,
                "executions_30d": executions,
                "plan_name": plan_name,
            }
        )

    return {"items": items, "total": total, "page": page, "page_size": page_size}


def set_developer_active(
    db: Session,
    *,
    admin: User,
    user_id: int,
    is_active: bool,
) -> User:
    user = db.get(User, user_id)
    if user is None or user.is_superuser:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Developer not found")
    user.is_active = is_active
    db.add(user)
    write_audit(
        db,
        action="admin.developer.activation",
        actor_user_id=admin.id,
        resource_type="user",
        resource_id=str(user.id),
        details={"is_active": is_active, "email": user.email},
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return user


def list_applications_admin(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    is_active: bool | None = None,
) -> dict:
    query = select(Client)
    count_query = select(func.count(Client.id))
    if search:
        like = f"%{search}%"
        query = query.where(or_(Client.name.like(like), Client.slug.like(like)))
        count_query = count_query.where(or_(Client.name.like(like), Client.slug.like(like)))
    if is_active is not None:
        query = query.where(Client.is_active.is_(is_active))
        count_query = count_query.where(Client.is_active.is_(is_active))

    total = int(db.scalar(count_query) or 0)
    rows = db.scalars(
        query.order_by(Client.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = []
    for client in rows:
        owner = db.get(User, client.owner_user_id)
        key_count = int(
            db.scalar(select(func.count(ApiKey.id)).where(ApiKey.client_id == client.id))
            or 0
        )
        items.append(
            {
                "id": client.id,
                "name": client.name,
                "slug": client.slug,
                "is_active": client.is_active,
                "owner_user_id": client.owner_user_id,
                "owner_email": owner.email if owner else None,
                "daily_execution_limit": client.daily_execution_limit,
                "monthly_execution_limit": client.monthly_execution_limit,
                "rate_limit_per_minute": client.rate_limit_per_minute,
                "api_keys_count": key_count,
                "created_at": client.created_at,
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def set_application_active_admin(
    db: Session,
    *,
    admin: User,
    client_id: int,
    is_active: bool,
) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    client.is_active = is_active
    db.add(client)
    write_audit(
        db,
        action="admin.application.activation",
        actor_user_id=admin.id,
        client_id=client.id,
        resource_type="client",
        resource_id=str(client.id),
        details={"is_active": is_active, "name": client.name},
        commit=False,
    )
    db.commit()
    db.refresh(client)
    return client


def update_application_quota(
    db: Session,
    *,
    admin: User,
    client_id: int,
    daily_execution_limit: int | None,
    monthly_execution_limit: int | None,
    rate_limit_per_minute: int | None,
) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    if daily_execution_limit is not None:
        client.daily_execution_limit = daily_execution_limit
    if monthly_execution_limit is not None:
        client.monthly_execution_limit = monthly_execution_limit
    if rate_limit_per_minute is not None:
        client.rate_limit_per_minute = rate_limit_per_minute
    db.add(client)
    write_audit(
        db,
        action="admin.application.quota_update",
        actor_user_id=admin.id,
        client_id=client.id,
        resource_type="client",
        resource_id=str(client.id),
        details={
            "daily_execution_limit": client.daily_execution_limit,
            "monthly_execution_limit": client.monthly_execution_limit,
            "rate_limit_per_minute": client.rate_limit_per_minute,
        },
        commit=False,
    )
    db.commit()
    db.refresh(client)
    return client


def list_api_keys_admin(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
) -> dict:
    query = select(ApiKey)
    count_query = select(func.count(ApiKey.id))
    if search:
        like = f"%{search}%"
        query = query.where(or_(ApiKey.name.like(like), ApiKey.key_prefix.like(like)))
        count_query = count_query.where(
            or_(ApiKey.name.like(like), ApiKey.key_prefix.like(like))
        )
    total = int(db.scalar(count_query) or 0)
    rows = db.scalars(
        query.order_by(ApiKey.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = []
    for key in rows:
        client = db.get(Client, key.client_id)
        items.append(
            {
                "id": key.id,
                "name": key.name,
                "key_prefix": key.key_prefix,
                "masked_key": key.masked_key,
                "client_id": key.client_id,
                "client_name": client.name if client else None,
                "expires_at": key.expires_at,
                "revoked_at": key.revoked_at,
                "last_used_at": key.last_used_at,
                "created_at": key.created_at,
                "is_active": key.is_active,
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def revoke_api_key_admin(db: Session, *, admin: User, api_key_id: int) -> ApiKey:
    key = db.get(ApiKey, api_key_id)
    if key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
    if key.revoked_at is None:
        key.revoked_at = utcnow()
        db.add(key)
        write_audit(
            db,
            action="admin.api_key.revoked",
            actor_user_id=admin.id,
            client_id=key.client_id,
            resource_type="api_key",
            resource_id=str(key.id),
            details={"key_prefix": key.key_prefix, "name": key.name},
            commit=False,
        )
        db.commit()
        db.refresh(key)
    return key


def list_executions_admin(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    status_filter: str | None = None,
    success: bool | None = None,
) -> dict:
    query = select(ExecutionLog)
    count_query = select(func.count(ExecutionLog.id))
    if search:
        like = f"%{search}%"
        query = query.where(
            or_(ExecutionLog.submission_id.like(like), ExecutionLog.status.like(like))
        )
        count_query = count_query.where(
            or_(ExecutionLog.submission_id.like(like), ExecutionLog.status.like(like))
        )
    if status_filter:
        query = query.where(ExecutionLog.status == status_filter)
        count_query = count_query.where(ExecutionLog.status == status_filter)
    if success is not None:
        query = query.where(ExecutionLog.success.is_(success))
        count_query = count_query.where(ExecutionLog.success.is_(success))

    total = int(db.scalar(count_query) or 0)
    rows = db.scalars(
        query.order_by(ExecutionLog.requested_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = []
    for row in rows:
        client = db.get(Client, row.client_id)
        items.append(
            {
                "id": row.id,
                "submission_id": row.submission_id,
                "client_id": row.client_id,
                "client_name": client.name if client else None,
                "language_id": row.language_id,
                "status": row.status,
                "status_id": row.status_id,
                "execution_time": row.execution_time,
                "memory_kb": row.memory_kb,
                "success": row.success,
                "requested_at": row.requested_at,
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def list_plans_admin(db: Session) -> list[SubscriptionPlan]:
    return list(db.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.id.asc())).all())


def create_plan(db: Session, *, admin: User, payload: dict) -> SubscriptionPlan:
    existing = db.scalar(
        select(SubscriptionPlan).where(SubscriptionPlan.slug == payload["slug"])
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Plan slug already exists")
    plan = SubscriptionPlan(**payload)
    db.add(plan)
    db.flush()
    write_audit(
        db,
        action="admin.plan.created",
        actor_user_id=admin.id,
        resource_type="subscription_plan",
        resource_id=str(plan.id),
        details={"slug": plan.slug, "name": plan.name},
        commit=False,
    )
    db.commit()
    db.refresh(plan)
    return plan


def update_plan(db: Session, *, admin: User, plan_id: int, payload: dict) -> SubscriptionPlan:
    plan = db.get(SubscriptionPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")
    for key, value in payload.items():
        if value is not None:
            setattr(plan, key, value)
    db.add(plan)
    write_audit(
        db,
        action="admin.plan.updated",
        actor_user_id=admin.id,
        resource_type="subscription_plan",
        resource_id=str(plan.id),
        details=payload,
        commit=False,
    )
    db.commit()
    db.refresh(plan)
    return plan


def list_audit_logs(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
) -> dict:
    from app.db.models import AuditLog

    query = select(AuditLog)
    count_query = select(func.count(AuditLog.id))
    if search:
        like = f"%{search}%"
        query = query.where(
            or_(AuditLog.action.like(like), AuditLog.resource_type.like(like))
        )
        count_query = count_query.where(
            or_(AuditLog.action.like(like), AuditLog.resource_type.like(like))
        )
    total = int(db.scalar(count_query) or 0)
    rows = db.scalars(
        query.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = []
    for row in rows:
        actor = db.get(User, row.actor_user_id) if row.actor_user_id else None
        items.append(
            {
                "id": row.id,
                "actor_user_id": row.actor_user_id,
                "actor_email": actor.email if actor else None,
                "client_id": row.client_id,
                "action": row.action,
                "resource_type": row.resource_type,
                "resource_id": row.resource_id,
                "details": row.details,
                "ip_address": row.ip_address,
                "created_at": row.created_at,
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}
