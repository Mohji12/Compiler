"""Read-only dashboard aggregations for authenticated developers."""

from datetime import datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.base import utcnow
from app.db.models import (
    ApiKey,
    Client,
    ClientMember,
    ExecutionLog,
    SubscriptionPlan,
)
from app.services.judge0_service import Judge0Service
from app.services.usage_service import get_usage_snapshot


LANGUAGE_NAMES = {
    71: "Python",
    62: "Java",
    60: "C",
    54: "C++",
    63: "JavaScript",
    64: "TypeScript",
    92: "PHP",
    70: "Go",
    73: "Rust",
}


def _user_client_ids(db: Session, user_id: int, is_superuser: bool) -> list[int]:
    if is_superuser:
        return list(db.scalars(select(Client.id)).all())
    return list(
        db.scalars(
            select(ClientMember.client_id).where(ClientMember.user_id == user_id)
        ).all()
    )


def _period_start(days: int) -> datetime:
    return utcnow() - timedelta(days=days)


async def build_overview(db: Session, user) -> dict:
    client_ids = _user_client_ids(db, user.id, user.is_superuser)
    days = 30
    start = _period_start(days)

    clients = list(
        db.scalars(select(Client).where(Client.id.in_(client_ids))).all()
    ) if client_ids else []

    api_keys = list(
        db.scalars(select(ApiKey).where(ApiKey.client_id.in_(client_ids))).all()
    ) if client_ids else []

    active_keys = sum(1 for key in api_keys if key.is_active)
    revoked_keys = sum(1 for key in api_keys if key.is_revoked)

    total = successful = failed = 0
    avg_time = None
    total_memory = None

    if client_ids:
        stats = db.execute(
            select(
                func.count(ExecutionLog.id),
                func.sum(case((ExecutionLog.success.is_(True), 1), else_=0)),
                func.avg(ExecutionLog.execution_time),
                func.sum(ExecutionLog.memory_kb),
            ).where(
                ExecutionLog.client_id.in_(client_ids),
                ExecutionLog.requested_at >= start,
            )
        ).one()
        total = int(stats[0] or 0)
        successful = int(stats[1] or 0)
        failed = max(total - successful, 0)
        avg_time = float(stats[2]) if stats[2] is not None else None
        total_memory = int(stats[3]) if stats[3] is not None else None

    # Aggregate quota across owned clients (primary client first).
    monthly_used = daily_used = 0
    monthly_limit = settings.default_monthly_execution_limit
    daily_limit = settings.default_daily_execution_limit
    rpm = settings.default_rate_limit_per_minute
    if clients:
        primary = clients[0]
        snap = get_usage_snapshot(db, primary)
        monthly_used = snap["monthly"]["used"]
        monthly_limit = snap["monthly"]["limit"]
        daily_used = snap["daily"]["used"]
        daily_limit = snap["daily"]["limit"]
        rpm = snap["rate_limit_per_minute"]

    success_rate = round((successful / total) * 100, 2) if total else 0.0

    activity = _activity_series(db, client_ids, days)
    languages = _language_shares(db, client_ids, days)
    recent = _recent_executions(db, client_ids, limit=8)
    health = await _health_snapshot()

    return {
        "kpis": {
            "total_executions": total,
            "successful_executions": successful,
            "failed_executions": failed,
            "success_rate": success_rate,
            "average_execution_time": avg_time,
            "total_memory_kb": total_memory,
            "active_api_keys": active_keys,
            "revoked_api_keys": revoked_keys,
            "total_api_keys": len(api_keys),
            "applications_count": len(clients),
            "monthly_used": monthly_used,
            "monthly_limit": monthly_limit,
            "monthly_remaining": max(monthly_limit - monthly_used, 0),
            "daily_used": daily_used,
            "daily_limit": daily_limit,
            "daily_remaining": max(daily_limit - daily_used, 0),
            "rate_limit_per_minute": rpm,
        },
        "activity": activity,
        "languages": languages,
        "recent_executions": recent,
        "health": health,
    }


def build_analytics(db: Session, user, *, days: int = 30) -> dict:
    client_ids = _user_client_ids(db, user.id, user.is_superuser)
    start = _period_start(days)

    activity = _activity_series(db, client_ids, days)
    languages = _language_shares(db, client_ids, days)

    by_app = []
    by_key = []
    status_dist = []
    avg_trend = []

    if client_ids:
        app_rows = db.execute(
            select(Client.id, Client.name, func.count(ExecutionLog.id))
            .join(ExecutionLog, ExecutionLog.client_id == Client.id)
            .where(
                ExecutionLog.client_id.in_(client_ids),
                ExecutionLog.requested_at >= start,
            )
            .group_by(Client.id, Client.name)
            .order_by(func.count(ExecutionLog.id).desc())
        ).all()
        by_app = [
            {"client_id": row[0], "client_name": row[1], "executions": int(row[2])}
            for row in app_rows
        ]

        key_rows = db.execute(
            select(
                ExecutionLog.api_key_id,
                ApiKey.key_prefix,
                ApiKey.name,
                func.count(ExecutionLog.id),
            )
            .outerjoin(ApiKey, ApiKey.id == ExecutionLog.api_key_id)
            .where(
                ExecutionLog.client_id.in_(client_ids),
                ExecutionLog.requested_at >= start,
            )
            .group_by(ExecutionLog.api_key_id, ApiKey.key_prefix, ApiKey.name)
            .order_by(func.count(ExecutionLog.id).desc())
        ).all()
        by_key = [
            {
                "api_key_id": row[0],
                "key_prefix": row[1],
                "key_name": row[2],
                "executions": int(row[3]),
            }
            for row in key_rows
        ]

        status_rows = db.execute(
            select(ExecutionLog.status, func.count(ExecutionLog.id))
            .where(
                ExecutionLog.client_id.in_(client_ids),
                ExecutionLog.requested_at >= start,
            )
            .group_by(ExecutionLog.status)
        ).all()
        status_dist = [
            {"status": row[0] or "Unknown", "count": int(row[1])} for row in status_rows
        ]

        trend_rows = db.execute(
            select(
                func.date(ExecutionLog.requested_at),
                func.avg(ExecutionLog.execution_time),
            )
            .where(
                ExecutionLog.client_id.in_(client_ids),
                ExecutionLog.requested_at >= start,
                ExecutionLog.execution_time.is_not(None),
            )
            .group_by(func.date(ExecutionLog.requested_at))
            .order_by(func.date(ExecutionLog.requested_at))
        ).all()
        avg_trend = [
            {
                "date": str(row[0]),
                "average_execution_time": float(row[1]) if row[1] is not None else None,
            }
            for row in trend_rows
        ]

    return {
        "activity": activity,
        "languages": languages,
        "by_application": by_app,
        "by_api_key": by_key,
        "status_distribution": status_dist,
        "average_execution_time_trend": avg_trend,
    }


def list_executions(
    db: Session,
    user,
    *,
    page: int = 1,
    page_size: int = 20,
    client_id: int | None = None,
    language_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
) -> dict:
    client_ids = _user_client_ids(db, user.id, user.is_superuser)
    if not client_ids:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}

    query = select(ExecutionLog).where(ExecutionLog.client_id.in_(client_ids))
    count_query = select(func.count(ExecutionLog.id)).where(
        ExecutionLog.client_id.in_(client_ids)
    )

    if client_id is not None:
        if client_id not in client_ids:
            return {"items": [], "total": 0, "page": page, "page_size": page_size}
        query = query.where(ExecutionLog.client_id == client_id)
        count_query = count_query.where(ExecutionLog.client_id == client_id)
    if language_id is not None:
        query = query.where(ExecutionLog.language_id == language_id)
        count_query = count_query.where(ExecutionLog.language_id == language_id)
    if status:
        query = query.where(ExecutionLog.status == status)
        count_query = count_query.where(ExecutionLog.status == status)
    if search:
        like = f"%{search}%"
        query = query.where(
            (ExecutionLog.submission_id.like(like))
            | (ExecutionLog.status.like(like))
        )
        count_query = count_query.where(
            (ExecutionLog.submission_id.like(like))
            | (ExecutionLog.status.like(like))
        )

    total = int(db.scalar(count_query) or 0)
    rows = db.scalars(
        query.order_by(ExecutionLog.requested_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    client_map = {
        c.id: c.name
        for c in db.scalars(select(Client).where(Client.id.in_(client_ids))).all()
    }
    key_ids = [r.api_key_id for r in rows if r.api_key_id]
    key_map = {}
    if key_ids:
        key_map = {
            k.id: k.key_prefix
            for k in db.scalars(select(ApiKey).where(ApiKey.id.in_(key_ids))).all()
        }

    items = [
        {
            "id": row.id,
            "submission_id": row.submission_id,
            "client_id": row.client_id,
            "client_name": client_map.get(row.client_id),
            "api_key_id": row.api_key_id,
            "api_key_prefix": key_map.get(row.api_key_id),
            "language_id": row.language_id,
            "status_id": row.status_id,
            "status": row.status,
            "execution_time": row.execution_time,
            "memory_kb": row.memory_kb,
            "success": row.success,
            "requested_at": row.requested_at,
        }
        for row in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def list_plans(db: Session) -> list[SubscriptionPlan]:
    return list(
        db.scalars(
            select(SubscriptionPlan)
            .where(SubscriptionPlan.is_active.is_(True))
            .order_by(SubscriptionPlan.monthly_execution_limit.asc())
        ).all()
    )


def _activity_series(db: Session, client_ids: list[int], days: int) -> list[dict]:
    if not client_ids:
        return []
    start = _period_start(days)
    rows = db.execute(
        select(
            func.date(ExecutionLog.requested_at),
            func.count(ExecutionLog.id),
            func.sum(case((ExecutionLog.success.is_(True), 1), else_=0)),
        )
        .where(
            ExecutionLog.client_id.in_(client_ids),
            ExecutionLog.requested_at >= start,
        )
        .group_by(func.date(ExecutionLog.requested_at))
        .order_by(func.date(ExecutionLog.requested_at))
    ).all()

    by_date = {
        str(row[0]): {
            "date": str(row[0]),
            "total": int(row[1]),
            "successful": int(row[2] or 0),
            "failed": int(row[1]) - int(row[2] or 0),
        }
        for row in rows
    }

    series = []
    for offset in range(days - 1, -1, -1):
        day = (utcnow() - timedelta(days=offset)).strftime("%Y-%m-%d")
        series.append(
            by_date.get(
                day,
                {"date": day, "total": 0, "successful": 0, "failed": 0},
            )
        )
    return series


def _language_shares(db: Session, client_ids: list[int], days: int) -> list[dict]:
    if not client_ids:
        return []
    start = _period_start(days)
    rows = db.execute(
        select(ExecutionLog.language_id, func.count(ExecutionLog.id))
        .where(
            ExecutionLog.client_id.in_(client_ids),
            ExecutionLog.requested_at >= start,
        )
        .group_by(ExecutionLog.language_id)
        .order_by(func.count(ExecutionLog.id).desc())
    ).all()
    return [
        {
            "language_id": row[0],
            "language_name": LANGUAGE_NAMES.get(row[0], f"Language {row[0]}"),
            "count": int(row[1]),
        }
        for row in rows
    ]


def _recent_executions(db: Session, client_ids: list[int], limit: int = 8) -> list[dict]:
    if not client_ids:
        return []
    rows = db.scalars(
        select(ExecutionLog)
        .where(ExecutionLog.client_id.in_(client_ids))
        .order_by(ExecutionLog.requested_at.desc())
        .limit(limit)
    ).all()
    client_map = {
        c.id: c.name
        for c in db.scalars(select(Client).where(Client.id.in_(client_ids))).all()
    }
    return [
        {
            "id": row.id,
            "submission_id": row.submission_id,
            "client_id": row.client_id,
            "client_name": client_map.get(row.client_id),
            "api_key_id": row.api_key_id,
            "api_key_prefix": None,
            "language_id": row.language_id,
            "status_id": row.status_id,
            "status": row.status,
            "execution_time": row.execution_time,
            "memory_kb": row.memory_kb,
            "success": row.success,
            "requested_at": row.requested_at,
        }
        for row in rows
    ]


async def _health_snapshot() -> dict:
    backend = "healthy"
    judge0 = "unhealthy"
    database = "healthy"
    try:
        service = Judge0Service()
        try:
            ok = await service.check_health()
            judge0 = "healthy" if ok else "unhealthy"
        finally:
            await service.close()
    except Exception:
        judge0 = "unhealthy"

    return {
        "backend": backend,
        "judge0": judge0,
        "database": database,
        "workers": "unknown",
    }
