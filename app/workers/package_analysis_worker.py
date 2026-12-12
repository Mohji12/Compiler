"""
Isolated dependency preparation worker.

Responsibilities:
- Refresh project analysis virtualenvs from locked, approved packages
- Use only the default package index with pinned requirement files
- Enforce install timeouts and write a heartbeat for Docker healthchecks
- Wait for MySQL with bounded retries before polling

Does NOT:
- Accept arbitrary shell commands or custom indexes
- Install packages into the FastAPI image
- Execute user source code
- Mount or talk to the Docker socket
"""

from __future__ import annotations

import os
import signal
import sys
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.config import settings
from app.db.models import ProjectDependency, PythonProject, User
from app.db.session import SessionLocal
from app.db.wait import wait_for_database
from app.logger import logger
from app.services import lsp_service

HEARTBEAT = Path(os.getenv("PACKAGE_WORKER_HEARTBEAT", "/tmp/worker.heartbeat"))
POLL_SECONDS = int(os.getenv("PACKAGE_WORKER_POLL_SECONDS", "15"))
INSTALL_TIMEOUT = int(os.getenv("PACKAGE_INSTALL_TIMEOUT_SECONDS", "120"))
_running = True


def _handle_signal(signum, _frame):
    global _running
    logger.info("package_worker received signal %s — shutting down", signum)
    _running = False


def _touch_heartbeat() -> None:
    HEARTBEAT.parent.mkdir(parents=True, exist_ok=True)
    HEARTBEAT.write_text(str(time.time()), encoding="utf-8")


def _projects_needing_analysis(db):
    projects = (
        db.scalars(
            select(PythonProject).options(
                joinedload(PythonProject.dependencies).joinedload(ProjectDependency.package)
            )
        )
        .unique()
        .all()
    )
    out = []
    for project in projects:
        lock = project.lockfile_json or {}
        deps = list(project.dependencies or [])
        if not deps:
            continue
        if lock.get("analysis_ready") is True:
            continue
        out.append(project)
    return out


def _refresh_one(db, project: PythonProject) -> None:
    user = db.get(User, project.owner_user_id)
    if user is None:
        logger.warning("package_worker: missing owner for project %s", project.id)
        return

    os.environ.setdefault("PIP_DEFAULT_TIMEOUT", str(min(INSTALL_TIMEOUT, 60)))
    result = lsp_service.refresh_project_packages(db, user=user, project_id=project.id)
    logger.info(
        "package_worker refresh project_id=%s ok=%s installed=%s",
        project.id,
        result.get("ok"),
        len(result.get("installed") or []),
    )


def run_forever() -> int:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)
    _touch_heartbeat()
    logger.info(
        "package_analysis_worker starting poll=%ss timeout=%ss db_host=%s redis_host=%s",
        POLL_SECONDS,
        INSTALL_TIMEOUT,
        settings.db_host,
        settings.redis_host or "(unset)",
    )

    wait_for_database(label="package_worker")
    _touch_heartbeat()

    while _running:
        _touch_heartbeat()
        db = None
        try:
            db = SessionLocal()
            for project in _projects_needing_analysis(db):
                if not _running:
                    break
                try:
                    _refresh_one(db, project)
                except Exception as exc:  # noqa: BLE001 — keep worker alive
                    logger.warning(
                        "package_worker failed project_id=%s: %s",
                        project.id,
                        type(exc).__name__,
                    )
                    db.rollback()
        except Exception as exc:  # noqa: BLE001 — reconnect next poll
            logger.warning(
                "package_worker poll error host=%s: %s",
                settings.db_host,
                type(exc).__name__,
            )
            if db is not None:
                try:
                    db.rollback()
                except Exception:  # noqa: BLE001
                    pass
            time.sleep(min(POLL_SECONDS, 5))
        finally:
            if db is not None:
                db.close()
        for _ in range(POLL_SECONDS):
            if not _running:
                break
            time.sleep(1)
            _touch_heartbeat()

    logger.info("package_analysis_worker stopped")
    return 0


if __name__ == "__main__":
    sys.exit(run_forever())
