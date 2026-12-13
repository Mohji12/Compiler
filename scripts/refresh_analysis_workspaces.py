#!/usr/bin/env python3
"""Rewrite pyrightconfig for all project analysis workspaces and mark refresh needed.

Safe to run on staging after deploying Phase 15.16 images. Does not touch Judge0,
database volumes credentials, or FastAPI /opt/venv. Marks lockfile analysis_ready=False
so the package worker re-syncs overlays; shared baked packages resolve via
ANALYSIS_SITE_PACKAGES without per-project reinstall.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.db.models import PythonProject, User
from app.db.session import SessionLocal
from app.runtime.approved_python_packages import ENHANCED_PYTHON_VERSION
from app.services import lsp_service


def main() -> int:
    db = SessionLocal()
    rewritten = 0
    marked = 0
    try:
        projects = (
            db.scalars(
                select(PythonProject).options(
                    joinedload(PythonProject.dependencies)
                )
            )
            .unique()
            .all()
        )
        for project in projects:
            if not project.is_active:
                continue
            user = db.get(User, project.owner_user_id)
            if user is None:
                continue
            workspace = lsp_service.workspace_for(user.id, project.id)
            runtime_id = lsp_service._runtime_id_for_project_version(project.python_version)
            # Rewrite config only; create analysis venv when packages need overlay install.
            if project.dependencies:
                lsp_service.ensure_analysis_venv(workspace)
            lsp_service.ensure_workspace_config(
                workspace,
                python_version=project.python_version or ENHANCED_PYTHON_VERSION,
                runtime_id=runtime_id,
            )
            rewritten += 1
            lock = dict(project.lockfile_json or {})
            if project.dependencies:
                lock["analysis_ready"] = False
                project.lockfile_json = lock
                db.add(project)
                marked += 1
        db.commit()
        print(
            f"Rewrote pyrightconfig for {rewritten} workspaces; "
            f"marked {marked} projects for package-worker refresh."
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
