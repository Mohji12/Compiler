"""Bounded database readiness helpers for container startup."""

from __future__ import annotations

import os
import time

import pymysql

from app.config import settings
from app.logger import logger


def wait_for_database(*, label: str = "service") -> None:
    """
    Block until MySQL accepts connections, or raise after bounded retries.

    Uses pymysql directly so SQLAlchemy engine creation can stay lazy/simple.
    """
    retries = int(os.getenv("DB_CONNECT_RETRIES", "30"))
    delay = float(os.getenv("DB_CONNECT_RETRY_DELAY_SECONDS", "2"))
    connect_timeout = int(getattr(settings, "db_connect_timeout", 10) or 10)

    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            conn = pymysql.connect(
                host=settings.db_host,
                port=settings.db_port,
                user=settings.db_user,
                password=settings.db_password,
                database=settings.db_name,
                connect_timeout=connect_timeout,
                charset="utf8mb4",
            )
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
            finally:
                conn.close()
            logger.info(
                "%s database ready host=%s db=%s attempt=%s/%s",
                label,
                settings.db_host,
                settings.db_name,
                attempt,
                retries,
            )
            return
        except Exception as exc:  # noqa: BLE001 — retry until bound
            last_error = exc
            logger.warning(
                "%s database not ready host=%s attempt=%s/%s error=%s",
                label,
                settings.db_host,
                attempt,
                retries,
                type(exc).__name__,
            )
            if attempt < retries:
                time.sleep(delay)

    raise RuntimeError(
        f"{label} could not connect to MySQL at "
        f"{settings.db_host}:{settings.db_port}/{settings.db_name} "
        f"after {retries} attempts: {last_error}"
    )
