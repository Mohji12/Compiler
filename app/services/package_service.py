"""Python package catalogue, projects and dependency lockfile services."""

from __future__ import annotations

import re
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.db.base import utcnow
from app.db.models import (
    InstallJobStatus,
    Package,
    PackageApprovalStatus,
    PackageCacheMetadata,
    PackageInstallJob,
    PackageVersion,
    ProjectDependency,
    PythonProject,
    RuntimeEnvironment,
    RuntimeProfile,
    User,
)
from app.runtime.approved_python_packages import (
    ENHANCED_PYTHON_VERSION,
)
from app.runtime.registry import (
    RUNTIME_PYTHON_ENHANCED,
    RUNTIME_PYTHON_STANDARD,
    get_runtime,
    runtime_for_python_version,
)
from app.services.audit_service import write_audit

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9]$|^[A-Za-z0-9]$")
_VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._+-]*$")


def normalize_package_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip().lower())


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:120] or "project"


def enhanced_preinstalled_packages() -> dict[str, str]:
    return dict(get_runtime(RUNTIME_PYTHON_ENHANCED).packages)


def ensure_default_runtimes(db: Session) -> None:
    """Idempotently ensure standard + enhanced runtime rows exist and stay synced."""
    from app.config import settings as _settings

    standard_spec = get_runtime(RUNTIME_PYTHON_STANDARD)
    standard = db.scalar(
        select(RuntimeEnvironment).where(RuntimeEnvironment.slug == standard_spec.db_slug)
    )
    if standard is None:
        db.add(
            RuntimeEnvironment(
                name=standard_spec.name,
                slug=standard_spec.db_slug,
                profile=RuntimeProfile.standard.value,
                python_version=standard_spec.python_version,
                judge0_language_id=standard_spec.execution.language_id,
                execution_enabled=True,
                description=standard_spec.description,
                preinstalled_packages=dict(standard_spec.packages),
                notes="Verified: numpy/pandas/requests/matplotlib are NOT present in Judge0.",
            )
        )

    enhanced_spec = get_runtime(RUNTIME_PYTHON_ENHANCED)
    enhanced = db.scalar(
        select(RuntimeEnvironment).where(RuntimeEnvironment.slug == enhanced_spec.db_slug)
    )
    packages = dict(enhanced_spec.packages)
    enabled = bool(_settings.enhanced_python_enabled)
    notes = (
        "Trusted-local Enhanced executor with baked wheels. "
        "Not approved for public untrusted code until isolation review."
        if enabled
        else "Enhanced executor disabled (ENHANCED_PYTHON_ENABLED=false)."
    )
    if enhanced is None:
        db.add(
            RuntimeEnvironment(
                name=enhanced_spec.name,
                slug=enhanced_spec.db_slug,
                profile=RuntimeProfile.python_with_libs.value,
                python_version=enhanced_spec.python_version,
                judge0_language_id=enhanced_spec.execution.language_id,
                execution_enabled=enabled,
                description=enhanced_spec.description,
                preinstalled_packages=packages,
                notes=notes,
            )
        )
    else:
        enhanced.name = enhanced_spec.name
        enhanced.python_version = enhanced_spec.python_version
        enhanced.judge0_language_id = enhanced_spec.execution.language_id
        enhanced.execution_enabled = enabled
        enhanced.preinstalled_packages = packages
        enhanced.notes = notes
        enhanced.description = enhanced_spec.description
        db.add(enhanced)
    db.commit()


def get_runtime_compat(db: Session) -> dict:
    ensure_default_runtimes(db)
    runtimes = list(db.scalars(select(RuntimeEnvironment).order_by(RuntimeEnvironment.id)).all())
    enhanced = next(
        (r for r in runtimes if r.profile == RuntimeProfile.python_with_libs.value),
        None,
    )
    enhanced_on = bool(enhanced and enhanced.execution_enabled and settings.enhanced_python_enabled)
    return {
        "python_versions": sorted({r.python_version for r in runtimes}),
        "judge0_language_id": 71,
        # Probe-driven availability lives on GET /runtimes; this flag means "Standard profile exists".
        "standard_execution_enabled": True,
        "enhanced_execution_enabled": enhanced_on,
        "dynamic_install_enabled": False,
        "notes": [
            "Python Standard uses Judge0 language 71 (no third-party packages).",
            "Python Enhanced uses the isolated executor with a fixed approved package set.",
            "Locking a package updates the project manifest; analysis pip installs into .analysis-venv.",
            "Execution availability requires Enhanced runtime enabled and a matching baked version.",
            "Arbitrary URLs, git repos, custom indexes and shell installs are rejected.",
            "Enhanced runtime is for trusted local/staging until production isolation review.",
        ],
        "runtimes": runtimes,
    }


def search_packages(
    db: Session,
    *,
    query: str | None = None,
    approved_only: bool = True,
) -> dict:
    ensure_default_runtimes(db)
    stmt = select(Package).options(joinedload(Package.versions))
    if approved_only:
        stmt = stmt.where(
            Package.approval_status == PackageApprovalStatus.approved.value,
            Package.is_active.is_(True),
        )
    if query:
        like = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                Package.name.ilike(like),
                Package.normalized_name.ilike(like),
                Package.summary.ilike(like),
            )
        )
    packages = list(db.scalars(stmt.order_by(Package.name.asc())).unique().all())
    items = []
    for pkg in packages:
        versions = [
            v
            for v in pkg.versions
            if (not approved_only)
            or (
                v.approval_status == PackageApprovalStatus.approved.value
                and not v.is_yanked
            )
        ]
        versions.sort(key=lambda v: v.version, reverse=True)
        primary = versions[0].version if versions else None
        from app.runtime.environment_manager import package_status

        avail = package_status(
            pkg.name,
            primary,
            catalogue_available=pkg.approval_status == PackageApprovalStatus.approved.value,
        )
        items.append(
            {
                "id": pkg.id,
                "name": pkg.name,
                "normalized_name": pkg.normalized_name,
                "summary": pkg.summary,
                "description": pkg.description,
                "home_page": pkg.home_page,
                "approval_status": pkg.approval_status,
                "is_active": pkg.is_active,
                "pypi_project_url": pkg.pypi_project_url,
                "versions": versions,
                "catalogue_available": avail.catalogue_available,
                "runtime_preinstalled": avail.runtime_preinstalled,
                "analysis_available": avail.analysis_available,
                "execution_available": avail.execution_available,
            }
        )
    return {"items": items, "total": len(items)}


def get_package_versions(db: Session, *, package_name: str) -> Package:
    pkg = db.scalar(
        select(Package)
        .options(joinedload(Package.versions))
        .where(Package.normalized_name == normalize_package_name(package_name))
    )
    if pkg is None:
        raise HTTPException(status_code=404, detail="Package not found in approved catalogue")
    return pkg


def _get_owned_project(db: Session, *, user: User, project_id: int) -> PythonProject:
    project = db.scalar(
        select(PythonProject)
        .options(
            joinedload(PythonProject.dependencies).joinedload(ProjectDependency.package),
            joinedload(PythonProject.runtime),
        )
        .where(PythonProject.id == project_id)
    )
    if project is None or not project.is_active:
        raise HTTPException(status_code=404, detail="Project not found")
    if not user.is_superuser and project.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Project access denied")
    return project


def _dependency_status_fields(project: PythonProject, dep: ProjectDependency) -> dict:
    """Distinguish analysis vs execution availability (never fabricate execution success)."""
    from app.services import lsp_service

    lock = project.lockfile_json or {}
    analysis_ready = bool(lock.get("analysis_ready"))
    pkg_name = dep.package.name if dep.package else ""
    analysis_list = lock.get("analysis_packages") or []
    listed = any(str(item).startswith(f"{pkg_name}==") for item in analysis_list)
    shared_ok = lsp_service.shared_covers_package(pkg_name, dep.locked_version)
    analysis_available = (analysis_ready and listed) or shared_ok
    exec_ok = bool(
        settings.enhanced_python_enabled
        and _is_runtime_ready_version(pkg_name, dep.locked_version)
    )
    if exec_ok and analysis_available:
        installation_status = "available_for_execution"
    elif analysis_available:
        installation_status = "available_for_analysis"
    elif dep.status in {"locked", "succeeded"}:
        installation_status = "prepared"
    elif dep.status == "failed":
        installation_status = "failed"
    else:
        installation_status = dep.status or "downloaded"
    return {
        "analysis_available": analysis_available,
        "execution_available": exec_ok,
        "installation_status": installation_status,
        "runtime_ready": exec_ok,
        "compatibility": (
            "Matches Enhanced Python baked package set"
            if exec_ok
            else (
                "Analysis only — not available for Enhanced execution "
                "(version mismatch or Enhanced runtime disabled)"
                if analysis_available
                else "Locked in manifest; refresh analysis env to enable IntelliSense"
            )
        ),
    }


def _project_to_dict(project: PythonProject) -> dict:
    deps = []
    for dep in project.dependencies:
        extra = _dependency_status_fields(project, dep)
        deps.append(
            {
                "id": dep.id,
                "package_id": dep.package_id,
                "package_name": dep.package.name if dep.package else str(dep.package_id),
                "package_version_id": dep.package_version_id,
                "requested_version": dep.requested_version,
                "locked_version": dep.locked_version,
                "runtime_ready": extra["runtime_ready"],
                "status": dep.status,
                "summary": dep.package.summary if dep.package else None,
                "analysis_available": extra["analysis_available"],
                "execution_available": extra["execution_available"],
                "installation_status": extra["installation_status"],
                "compatibility": extra["compatibility"],
            }
        )
    # Prefer linked runtime; fall back to global enhanced flag for Studio UX
    runtime_enabled = bool(
        (project.runtime and project.runtime.execution_enabled)
        or settings.enhanced_python_enabled
    )
    return {
        "id": project.id,
        "name": project.name,
        "slug": project.slug,
        "description": project.description,
        "python_version": project.python_version,
        "judge0_language_id": project.judge0_language_id,
        "runtime_environment_id": project.runtime_environment_id,
        "runtime_execution_enabled": runtime_enabled,
        "source_code": project.source_code if settings.retain_source_code else project.source_code,
        "lockfile_json": project.lockfile_json,
        "is_active": project.is_active,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
        "dependencies": deps,
        "dependency_count": len(deps),
    }


def create_project(db: Session, *, user: User, payload: dict) -> dict:
    ensure_default_runtimes(db)
    name = payload["name"].strip()
    slug_base = _slugify(name)
    slug = slug_base
    n = 1
    while db.scalar(
        select(PythonProject.id).where(
            PythonProject.owner_user_id == user.id,
            PythonProject.slug == slug,
        )
    ):
        n += 1
        slug = f"{slug_base}-{n}"

    python_version = payload.get("python_version") or ENHANCED_PYTHON_VERSION
    spec = runtime_for_python_version(python_version)
    runtime_row = db.scalar(
        select(RuntimeEnvironment).where(RuntimeEnvironment.slug == spec.db_slug)
    )
    project = PythonProject(
        owner_user_id=user.id,
        name=name,
        slug=slug,
        description=payload.get("description"),
        runtime_environment_id=runtime_row.id if runtime_row else None,
        python_version=python_version,
        judge0_language_id=71,
        source_code=payload.get("source_code") if settings.retain_source_code else payload.get("source_code"),
        lockfile_json={"packages": {}, "analysis_ready": False},
        is_active=True,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return get_project(db, user=user, project_id=project.id)


def list_projects(db: Session, *, user: User) -> dict:
    stmt = (
        select(PythonProject)
        .options(
            joinedload(PythonProject.dependencies).joinedload(ProjectDependency.package),
            joinedload(PythonProject.runtime),
        )
        .where(PythonProject.is_active.is_(True))
        .order_by(PythonProject.id.desc())
    )
    if not user.is_superuser:
        stmt = stmt.where(PythonProject.owner_user_id == user.id)
    projects = list(db.scalars(stmt).unique().all())
    return {"items": [_project_to_dict(p) for p in projects], "total": len(projects)}


def get_project(db: Session, *, user: User, project_id: int) -> dict:
    project = _get_owned_project(db, user=user, project_id=project_id)
    return _project_to_dict(project)


def update_project(db: Session, *, user: User, project_id: int, payload: dict) -> dict:
    project = _get_owned_project(db, user=user, project_id=project_id)
    if "name" in payload and payload["name"] is not None:
        project.name = payload["name"].strip()
    if "description" in payload:
        project.description = payload["description"]
    if "source_code" in payload:
        project.source_code = payload["source_code"]
    if "python_version" in payload and payload["python_version"]:
        project.python_version = payload["python_version"]
    db.add(project)
    db.commit()
    return get_project(db, user=user, project_id=project_id)


def delete_project(db: Session, *, user: User, project_id: int) -> dict:
    """Soft-delete an owned project (keeps audit trail / install job history)."""
    project = _get_owned_project(db, user=user, project_id=project_id)
    project.is_active = False
    db.add(project)
    db.commit()
    write_audit(
        db,
        actor_user_id=user.id,
        action="project.delete",
        resource_type="python_project",
        resource_id=str(project_id),
        details={"slug": project.slug},
    )
    return {"id": project_id, "deleted": True}


def _rewrite_analysis_config(project: PythonProject) -> None:
    """Refresh tenant pyrightconfig after lockfile changes (no user code execution)."""
    from app.logger import logger
    from app.services import lsp_service

    try:
        workspace = lsp_service.workspace_for(project.owner_user_id, project.id)
        spec = runtime_for_python_version(project.python_version)
        lsp_service.ensure_workspace_config(
            workspace,
            python_version=project.python_version,
            runtime_id=spec.id,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "analysis config rewrite failed project=%s err=%s",
            project.id,
            type(exc).__name__,
        )


def _rebuild_lockfile(project: PythonProject) -> dict:
    packages = {}
    for dep in project.dependencies:
        name = dep.package.normalized_name if dep.package else str(dep.package_id)
        packages[name] = {
            "version": dep.locked_version,
            "runtime_ready": dep.runtime_ready,
            "status": dep.status,
        }
    return {"packages": packages, "updated_at": utcnow().isoformat()}


def _is_runtime_ready_version(package_name: str, version: str) -> bool:
    """True when Enhanced runtime is enabled and the pin matches the baked image."""
    if not settings.enhanced_python_enabled:
        return False
    pre = enhanced_preinstalled_packages()
    key = normalize_package_name(package_name)
    return pre.get(key) == version


def _is_runtime_ready(db: Session, version: PackageVersion) -> bool:
    """True only when enhanced runtime is enabled AND package is listed as preinstalled."""
    ensure_default_runtimes(db)
    enhanced = db.scalar(
        select(RuntimeEnvironment).where(RuntimeEnvironment.slug == "python-with-libs")
    )
    if not enhanced or not enhanced.execution_enabled or not settings.enhanced_python_enabled:
        return False
    pkg_name = version.package.normalized_name if version.package else None
    if not pkg_name:
        return False
    return _is_runtime_ready_version(pkg_name, version.version)


def validate_project_for_enhanced_execution(
    db: Session, *, user: User, project_id: int
) -> PythonProject:
    """
    Reject Enhanced execution when the project locks a package/version that is
    not present in the baked Enhanced runtime (never silently route).
    """
    project = _get_owned_project(db, user=user, project_id=project_id)
    mismatches = []
    for dep in project.dependencies or []:
        name = dep.package.name if dep.package else str(dep.package_id)
        if not _is_runtime_ready_version(name, dep.locked_version):
            mismatches.append(f"{name}=={dep.locked_version}")
    if mismatches:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Project dependencies are not available in the Enhanced Python runtime: "
                + ", ".join(mismatches)
                + ". Use matching approved versions or Python Standard (stdlib only)."
            ),
        )
    return project


def request_install(
    db: Session,
    *,
    user: User,
    project_id: int,
    package_name: str,
    version: str | None = None,
) -> PackageInstallJob:
    if not _NAME_RE.match(package_name.strip()):
        raise HTTPException(status_code=400, detail="Invalid package name")
    if version and not _VERSION_RE.match(version):
        raise HTTPException(status_code=400, detail="Invalid package version")
    if "://" in package_name or package_name.startswith(("git+", "http:", "https:", "/")):
        raise HTTPException(status_code=400, detail="Arbitrary package URLs are not allowed")

    project = _get_owned_project(db, user=user, project_id=project_id)
    job = PackageInstallJob(
        project_id=project.id,
        requested_by_user_id=user.id,
        action="install",
        status=InstallJobStatus.queued.value,
        message="Queued for catalogue validation",
        details={"package_name": package_name, "version": version},
        runtime_ready=False,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return process_install_job(db, job_id=job.id)


def process_install_job(db: Session, *, job_id: int) -> PackageInstallJob:
    """Validate against catalogue and update lockfile. Never runs pip."""
    job = db.get(PackageInstallJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Install job not found")

    job.status = InstallJobStatus.validating.value
    job.started_at = utcnow()
    db.add(job)
    db.commit()

    details = job.details or {}
    package_name = details.get("package_name") or ""
    version = details.get("version")

    try:
        pkg = db.scalar(
            select(Package)
            .options(joinedload(Package.versions))
            .where(Package.normalized_name == normalize_package_name(package_name))
        )
        if pkg is None or pkg.approval_status != PackageApprovalStatus.approved.value:
            raise ValueError("Package is not in the approved catalogue")
        if not pkg.is_active:
            raise ValueError("Package is inactive")

        candidates = [
            v
            for v in pkg.versions
            if v.approval_status == PackageApprovalStatus.approved.value and not v.is_yanked
        ]
        if not candidates:
            raise ValueError("No approved versions available for this package")

        selected: Optional[PackageVersion]
        if version:
            selected = next((v for v in candidates if v.version == version), None)
            if selected is None:
                raise ValueError(f"Version {version} is not approved for {pkg.name}")
        else:
            selected = sorted(candidates, key=lambda v: v.version, reverse=True)[0]

        # Simple conflict: same package already locked to a different version is replaced
        # Transitive conflicts: declare unresolved for packages with unmet declared deps
        conflicts = []
        declared = (selected.dependencies_json or {}).get("requires") or []
        project = db.scalar(
            select(PythonProject)
            .options(
                joinedload(PythonProject.dependencies).joinedload(ProjectDependency.package)
            )
            .where(PythonProject.id == job.project_id)
        )
        installed = {
            d.package.normalized_name: d.locked_version
            for d in (project.dependencies if project else [])
            if d.package
        }
        for req in declared:
            # req like "numpy>=1.0" — only warn, do not auto-install transitive
            base = re.split(r"[<>=!~]", req, maxsplit=1)[0].strip()
            if base and normalize_package_name(base) not in installed and normalize_package_name(base) != pkg.normalized_name:
                conflicts.append(
                    f"Declared dependency '{req}' is not locked in this project; "
                    "add it explicitly from the approved catalogue."
                )

        runtime_ready = _is_runtime_ready(db, selected)
        existing = next(
            (d for d in project.dependencies if d.package_id == pkg.id),
            None,
        )
        if existing:
            existing.package_version_id = selected.id
            existing.requested_version = selected.version
            existing.locked_version = selected.version
            existing.runtime_ready = runtime_ready
            existing.status = "locked"
            db.add(existing)
        else:
            db.add(
                ProjectDependency(
                    project_id=project.id,
                    package_id=pkg.id,
                    package_version_id=selected.id,
                    requested_version=selected.version,
                    locked_version=selected.version,
                    runtime_ready=runtime_ready,
                    status="locked",
                )
            )
        db.flush()
        project = db.scalar(
            select(PythonProject)
            .options(
                joinedload(PythonProject.dependencies).joinedload(ProjectDependency.package)
            )
            .where(PythonProject.id == job.project_id)
        )
        lock = _rebuild_lockfile(project)
        # Force package worker / refresh to sync analysis env after lock changes.
        lock["analysis_ready"] = False
        project.lockfile_json = lock
        db.add(project)

        job.package_id = pkg.id
        job.package_version_id = selected.id
        job.runtime_ready = runtime_ready
        if conflicts:
            job.status = InstallJobStatus.conflict.value
            job.message = (
                f"Locked {pkg.name}=={selected.version} with dependency warnings. "
                "Package is NOT importable in Judge0 until the enhanced runtime is enabled."
            )
        else:
            job.status = InstallJobStatus.succeeded.value
            job.message = (
                f"Locked {pkg.name}=={selected.version} in project manifest. "
                + (
                    "Runtime-ready."
                    if runtime_ready
                    else "Not runtime-ready: enhanced Python executor is disabled; imports will fail on Judge0."
                )
            )
        job.details = {
            **details,
            "locked_version": selected.version,
            "warnings": conflicts,
            "runtime_ready": runtime_ready,
            "pip_executed": False,
        }
        job.finished_at = utcnow()
        db.add(job)
        write_audit(
            db,
            action="package.install.locked",
            actor_user_id=job.requested_by_user_id,
            resource_type="python_project",
            resource_id=str(project.id),
            details={
                "package": pkg.name,
                "version": selected.version,
                "runtime_ready": runtime_ready,
            },
            commit=False,
        )
        db.commit()
        db.refresh(job)
        _rewrite_analysis_config(project)
        return job
    except ValueError as exc:
        job.status = InstallJobStatus.failed.value
        job.message = str(exc)
        job.finished_at = utcnow()
        db.add(job)
        db.commit()
        db.refresh(job)
        return job


def remove_dependency(
    db: Session,
    *,
    user: User,
    project_id: int,
    package_name: str,
) -> dict:
    project = _get_owned_project(db, user=user, project_id=project_id)
    target = normalize_package_name(package_name)
    dep = next(
        (d for d in project.dependencies if d.package and d.package.normalized_name == target),
        None,
    )
    if dep is None:
        raise HTTPException(status_code=404, detail="Dependency not found on project")
    package_id = dep.package_id
    package_version_id = dep.package_version_id
    db.delete(dep)
    db.flush()
    # Drop stale relationship identity so rebuild does not touch the deleted row
    db.expire(project, ["dependencies"])
    project = _get_owned_project(db, user=user, project_id=project_id)
    lock = _rebuild_lockfile(project)
    # Force analysis-env worker to reinstall remaining packages after removal
    lock["analysis_ready"] = False
    project.lockfile_json = lock
    db.add(project)
    job = PackageInstallJob(
        project_id=project.id,
        requested_by_user_id=user.id,
        package_id=package_id,
        package_version_id=package_version_id,
        action="remove",
        status=InstallJobStatus.succeeded.value,
        message=f"Removed {package_name} from project lockfile",
        runtime_ready=False,
        started_at=utcnow(),
        finished_at=utcnow(),
        details={"package_name": package_name, "pip_executed": False},
    )
    db.add(job)
    db.commit()
    _rewrite_analysis_config(project)
    return get_project(db, user=user, project_id=project_id)


def change_dependency_version(
    db: Session,
    *,
    user: User,
    project_id: int,
    package_name: str,
    version: str,
) -> PackageInstallJob:
    return request_install(
        db,
        user=user,
        project_id=project_id,
        package_name=package_name,
        version=version,
    )


def get_install_job(db: Session, *, user: User, job_id: int) -> PackageInstallJob:
    job = db.get(PackageInstallJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Install job not found")
    _get_owned_project(db, user=user, project_id=job.project_id)
    return job


def export_requirements(db: Session, *, user: User, project_id: int) -> dict:
    project = _get_owned_project(db, user=user, project_id=project_id)
    lines = [
        f"{d.package.name}=={d.locked_version}"
        for d in sorted(project.dependencies, key=lambda x: x.package.name if x.package else "")
        if d.package
    ]
    header = [
        "# Generated by btcCode Studio",
        f"# project: {project.slug}",
        "# NOTE: lockfile only — packages are not installed into Judge0 unless enhanced runtime is enabled.",
        "",
    ]
    return {"project_id": project.id, "content": "\n".join(header + lines) + ("\n" if lines else "")}


def _dependency_service_health() -> str:
    """Best-effort health for the isolated package-analysis worker heartbeat."""
    import os
    from pathlib import Path

    heartbeat = Path(os.getenv("PACKAGE_WORKER_HEARTBEAT", "/tmp/pkg/worker.heartbeat"))
    # When running inside the API container, the worker heartbeat is not shared —
    # report configured URL presence or "degraded" rather than claiming healthy.
    if settings.package_service_url:
        return "configured"
    if heartbeat.exists():
        try:
            age = __import__("time").time() - float(heartbeat.read_text(encoding="utf-8").strip())
            return "healthy" if age < 120 else "stale"
        except Exception:  # noqa: BLE001
            return "unknown"
    return "unavailable"


def admin_package_stats(db: Session) -> dict:
    ensure_default_runtimes(db)
    packages = list(db.scalars(select(Package)).all())
    versions = list(db.scalars(select(PackageVersion)).all())
    jobs = list(db.scalars(select(PackageInstallJob)).all())
    caches = list(db.scalars(select(PackageCacheMetadata)).all())
    enhanced = db.scalar(
        select(RuntimeEnvironment).where(RuntimeEnvironment.slug == "python-with-libs")
    )
    return {
        "total_packages": len(packages),
        "approved_packages": sum(1 for p in packages if p.approval_status == "approved"),
        "pending_packages": sum(1 for p in packages if p.approval_status == "pending"),
        "blocked_packages": sum(1 for p in packages if p.approval_status == "blocked"),
        "total_versions": len(versions),
        "approved_versions": sum(1 for v in versions if v.approval_status == "approved"),
        "pending_versions": sum(1 for v in versions if v.approval_status == "pending"),
        "blocked_versions": sum(1 for v in versions if v.approval_status == "blocked"),
        "total_projects": db.scalar(select(func.count(PythonProject.id))) or 0,
        "total_dependencies": db.scalar(select(func.count(ProjectDependency.id))) or 0,
        "install_jobs_total": len(jobs),
        "install_jobs_failed": sum(1 for j in jobs if j.status == InstallJobStatus.failed.value),
        "install_jobs_succeeded": sum(1 for j in jobs if j.status == InstallJobStatus.succeeded.value),
        "cache_entries": len(caches),
        "cache_bytes_available": sum(c.size_bytes for c in caches if c.is_available),
        "dependency_service_health": _dependency_service_health(),
        "enhanced_runtime_enabled": bool(enhanced and enhanced.execution_enabled),
    }


def admin_set_package_status(
    db: Session,
    *,
    admin: User,
    package_id: int,
    approval_status: str,
) -> Package:
    pkg = db.get(Package, package_id)
    if pkg is None:
        raise HTTPException(status_code=404, detail="Package not found")
    pkg.approval_status = approval_status
    db.add(pkg)
    write_audit(
        db,
        action="admin.package.approval",
        actor_user_id=admin.id,
        resource_type="package",
        resource_id=str(pkg.id),
        details={"approval_status": approval_status, "name": pkg.name},
        commit=False,
    )
    db.commit()
    db.refresh(pkg)
    return pkg


def admin_set_version_status(
    db: Session,
    *,
    admin: User,
    version_id: int,
    approval_status: str,
) -> PackageVersion:
    version = db.get(PackageVersion, version_id)
    if version is None:
        raise HTTPException(status_code=404, detail="Package version not found")
    version.approval_status = approval_status
    db.add(version)
    write_audit(
        db,
        action="admin.package_version.approval",
        actor_user_id=admin.id,
        resource_type="package_version",
        resource_id=str(version.id),
        details={"approval_status": approval_status, "version": version.version},
        commit=False,
    )
    db.commit()
    db.refresh(version)
    return version


def admin_list_install_jobs(db: Session, *, page: int = 1, page_size: int = 20) -> dict:
    total = db.scalar(select(func.count(PackageInstallJob.id))) or 0
    rows = list(
        db.scalars(
            select(PackageInstallJob)
            .order_by(PackageInstallJob.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return {
        "items": rows,
        "total": int(total),
        "page": page,
        "page_size": page_size,
    }
