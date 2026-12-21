"""Quota and usage tracking services."""

from datetime import datetime
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.config import settings
from app.core.rate_limit import rate_limiter
from app.db.base import utcnow
from app.db.models import ApiUsageCounter, Client, ExecutionLog
from app.logger import logger

FeatureName = Literal["execution", "intellisense", "package_ops", "lsp_session"]


def _period_keys(now: datetime | None = None) -> tuple[str, str]:
    current = now or utcnow()
    return current.strftime("%Y-%m-%d"), current.strftime("%Y-%m")


def resolve_limits(client: Client) -> tuple[int, int, int]:
    daily = client.daily_execution_limit or settings.default_daily_execution_limit
    monthly = client.monthly_execution_limit or settings.default_monthly_execution_limit
    rpm = client.rate_limit_per_minute or settings.default_rate_limit_per_minute
    return daily, monthly, rpm


def resolve_feature_limits(client: Client, feature: FeatureName) -> tuple[int, int, int]:
    """Return (daily_limit, monthly_limit, rpm) for a feature bucket."""
    if feature == "execution":
        return resolve_limits(client)
    if feature == "intellisense":
        return (
            settings.default_daily_intellisense_limit,
            settings.default_monthly_intellisense_limit,
            settings.default_intellisense_rate_limit_per_minute,
        )
    if feature == "package_ops":
        return (
            settings.default_daily_package_ops_limit,
            settings.default_monthly_package_ops_limit,
            settings.default_package_ops_rate_limit_per_minute,
        )
    # lsp_session shares intellisense RPM but tracks separately
    return (
        settings.default_daily_intellisense_limit,
        settings.default_monthly_intellisense_limit,
        settings.default_intellisense_rate_limit_per_minute,
    )


def _counter_attr(feature: FeatureName) -> str:
    return {
        "execution": "execution_count",
        "intellisense": "intellisense_count",
        "package_ops": "package_ops_count",
        "lsp_session": "lsp_session_count",
    }[feature]


def _is_mysql_deadlock(exc: BaseException) -> bool:
    orig = getattr(exc, "orig", None)
    args = getattr(orig, "args", None) if orig is not None else None
    return bool(args) and args[0] == 1213


def _ensure_counter_row(
    db: Session,
    *,
    client_id: int,
    period_type: str,
    period_key: str,
) -> None:
    """Insert counter row if missing (no row lock). Safe under concurrency."""
    from sqlalchemy.dialects.mysql import insert as mysql_insert

    stmt = (
        mysql_insert(ApiUsageCounter)
        .values(
            client_id=client_id,
            period_type=period_type,
            period_key=period_key,
            execution_count=0,
            intellisense_count=0,
            package_ops_count=0,
            lsp_session_count=0,
        )
        .prefix_with("IGNORE")
    )
    try:
        db.execute(stmt)
        db.flush()
    except IntegrityError:
        pass


def _get_or_create_counter(
    db: Session,
    *,
    client_id: int,
    period_type: str,
    period_key: str,
) -> ApiUsageCounter:
    _ensure_counter_row(
        db, client_id=client_id, period_type=period_type, period_key=period_key
    )
    counter = db.scalar(
        select(ApiUsageCounter)
        .where(
            ApiUsageCounter.client_id == client_id,
            ApiUsageCounter.period_type == period_type,
            ApiUsageCounter.period_key == period_key,
        )
        .with_for_update()
    )
    if counter is None:
        raise RuntimeError("Failed to allocate usage counter")
    return counter


def enforce_rate_limit(client: Client, *, feature: FeatureName = "execution") -> None:
    _, _, rpm = resolve_feature_limits(client, feature)
    if not rate_limiter.allow(client.id, rpm, feature=feature):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded for {feature} ({rpm} requests per minute)",
        )


def reserve_quota(db: Session, client: Client) -> None:
    """Atomically reserve one execution against daily and monthly quotas."""
    reserve_feature_quota(db, client, feature="execution")


def reserve_feature_quota(
    db: Session,
    client: Client,
    *,
    feature: FeatureName,
) -> None:
    """
    Atomically reserve one unit of a feature quota.
    IntelliSense / package ops do not consume compiler execution quotas.
    Retries on MySQL deadlocks (common under concurrent first-use of a period key).
    """
    enforce_rate_limit(client, feature=feature)
    daily_limit, monthly_limit, _ = resolve_feature_limits(client, feature)
    day_key, month_key = _period_keys()
    attr = _counter_attr(feature)
    client_id = client.id

    last_exc: Exception | None = None
    for attempt in range(6):
        try:
            # Stable lock order: day then month
            daily = _get_or_create_counter(
                db,
                client_id=client_id,
                period_type="day",
                period_key=day_key,
            )
            monthly = _get_or_create_counter(
                db,
                client_id=client_id,
                period_type="month",
                period_key=month_key,
            )

            daily_used = getattr(daily, attr, 0) or 0
            monthly_used = getattr(monthly, attr, 0) or 0

            if daily_used >= daily_limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Daily {feature} quota exceeded ({daily_limit})",
                )
            if monthly_used >= monthly_limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Monthly {feature} quota exceeded ({monthly_limit})",
                )

            setattr(daily, attr, daily_used + 1)
            setattr(monthly, attr, monthly_used + 1)
            db.add(daily)
            db.add(monthly)
            db.commit()
            return
        except HTTPException:
            raise
        except OperationalError as exc:
            last_exc = exc
            if not _is_mysql_deadlock(exc):
                raise
            logger.warning(
                "Quota reserve deadlock (attempt %s) client=%s feature=%s",
                attempt + 1,
                client_id,
                feature,
            )
            db.rollback()
    if last_exc:
        raise last_exc
    raise RuntimeError("Quota reservation failed")


def get_usage_snapshot(db: Session, client: Client) -> dict:
    daily_limit, monthly_limit, rpm = resolve_limits(client)
    day_key, month_key = _period_keys()

    daily = db.scalar(
        select(ApiUsageCounter).where(
            ApiUsageCounter.client_id == client.id,
            ApiUsageCounter.period_type == "day",
            ApiUsageCounter.period_key == day_key,
        )
    )
    monthly = db.scalar(
        select(ApiUsageCounter).where(
            ApiUsageCounter.client_id == client.id,
            ApiUsageCounter.period_type == "month",
            ApiUsageCounter.period_key == month_key,
        )
    )

    daily_used = daily.execution_count if daily else 0
    monthly_used = monthly.execution_count if monthly else 0
    isense_daily_limit, isense_monthly_limit, isense_rpm = resolve_feature_limits(
        client, "intellisense"
    )
    pkg_daily_limit, pkg_monthly_limit, pkg_rpm = resolve_feature_limits(client, "package_ops")

    def _bucket(used: int, limit: int, period: str) -> dict:
        return {
            "period": period,
            "used": used,
            "limit": limit,
            "remaining": max(limit - used, 0),
        }

    return {
        "client_id": client.id,
        "rate_limit_per_minute": rpm,
        "daily": _bucket(daily_used, daily_limit, day_key),
        "monthly": _bucket(monthly_used, monthly_limit, month_key),
        "intellisense": {
            "rate_limit_per_minute": isense_rpm,
            "daily": _bucket(
                daily.intellisense_count if daily else 0,
                isense_daily_limit,
                day_key,
            ),
            "monthly": _bucket(
                monthly.intellisense_count if monthly else 0,
                isense_monthly_limit,
                month_key,
            ),
            "lsp_sessions_daily": daily.lsp_session_count if daily else 0,
        },
        "package_ops": {
            "rate_limit_per_minute": pkg_rpm,
            "daily": _bucket(
                daily.package_ops_count if daily else 0,
                pkg_daily_limit,
                day_key,
            ),
            "monthly": _bucket(
                monthly.package_ops_count if monthly else 0,
                pkg_monthly_limit,
                month_key,
            ),
        },
    }


def record_execution_log(
    db: Session,
    *,
    client_id: int,
    api_key_id: int | None,
    submission_id: str | None,
    language_id: int,
    status_id: int | None,
    status_label: str | None,
    execution_time: float | None,
    memory_kb: int | None,
    success: bool,
) -> ExecutionLog:
    log = ExecutionLog(
        client_id=client_id,
        api_key_id=api_key_id,
        submission_id=submission_id,
        language_id=language_id,
        status_id=status_id,
        status=status_label,
        execution_time=execution_time,
        memory_kb=memory_kb,
        success=success,
        requested_at=utcnow(),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    logger.info(
        "Recorded execution log client=%s submission=%s status=%s",
        client_id,
        submission_id,
        status_label,
    )
    return log
