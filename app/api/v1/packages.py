"""Authenticated package catalogue and Python project APIs (JWT or X-API-Key)."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

from app.core.deps import DbSession, PlatformAuth, SuperAdmin
from app.schemas.packages import (
    AdminPackageApprovalRequest,
    AdminPackageStatsResponse,
    ChangeVersionRequest,
    InstallJobResponse,
    InstallPackageRequest,
    PackageResponse,
    PackageSearchResponse,
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
    RequirementsExportResponse,
    RuntimeCompatResponse,
)
from app.services import package_service
from app.services.usage_service import reserve_feature_quota

router = APIRouter(tags=["packages"])


def _maybe_reserve_package_ops(db, principal: PlatformAuth) -> None:
    if principal.client is not None:
        reserve_feature_quota(db, principal.client, feature="package_ops")


def _package_response(pkg) -> dict:
    versions = [
        v
        for v in pkg.versions
        if v.approval_status == "approved" and not v.is_yanked
    ]
    return {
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
    }


@router.get("/packages/runtime", response_model=RuntimeCompatResponse)
def runtime_compat(db: DbSession, _: PlatformAuth):
    return package_service.get_runtime_compat(db)


@router.get("/packages/search", response_model=PackageSearchResponse)
def search_packages(
    db: DbSession,
    _: PlatformAuth,
    q: Optional[str] = None,
):
    return package_service.search_packages(db, query=q, approved_only=True)


@router.get("/packages/{package_name}", response_model=PackageResponse)
def get_package(package_name: str, db: DbSession, _: PlatformAuth):
    pkg = package_service.get_package_versions(db, package_name=package_name)
    return _package_response(pkg)


@router.get("/packages/{package_name}/versions")
def get_package_versions(package_name: str, db: DbSession, _: PlatformAuth):
    pkg = package_service.get_package_versions(db, package_name=package_name)
    versions = [
        {
            "id": v.id,
            "version": v.version,
            "requires_python": v.requires_python,
            "approval_status": v.approval_status,
            "is_yanked": v.is_yanked,
        }
        for v in pkg.versions
        if v.approval_status == "approved" and not v.is_yanked
    ]
    return {"name": pkg.name, "normalized_name": pkg.normalized_name, "versions": versions}


@router.post("/projects", response_model=ProjectResponse, status_code=201)
def create_project(payload: ProjectCreateRequest, db: DbSession, principal: PlatformAuth):
    return package_service.create_project(
        db, user=principal.user, payload=payload.model_dump()
    )


@router.get("/projects", response_model=ProjectListResponse)
def list_projects(db: DbSession, principal: PlatformAuth):
    return package_service.list_projects(db, user=principal.user)


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(project_id: int, db: DbSession, principal: PlatformAuth):
    return package_service.get_project(db, user=principal.user, project_id=project_id)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectUpdateRequest,
    db: DbSession,
    principal: PlatformAuth,
):
    return package_service.update_project(
        db,
        user=principal.user,
        project_id=project_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, db: DbSession, principal: PlatformAuth):
    return package_service.delete_project(db, user=principal.user, project_id=project_id)


@router.get("/projects/{project_id}/dependencies", response_model=ProjectResponse)
def list_dependencies(project_id: int, db: DbSession, principal: PlatformAuth):
    return package_service.get_project(db, user=principal.user, project_id=project_id)


@router.get("/projects/{project_id}/packages", response_model=ProjectResponse)
def list_project_packages(project_id: int, db: DbSession, principal: PlatformAuth):
    return package_service.get_project(db, user=principal.user, project_id=project_id)


@router.post(
    "/projects/{project_id}/dependencies/install",
    response_model=InstallJobResponse,
    status_code=202,
)
def install_dependency(
    project_id: int,
    payload: InstallPackageRequest,
    db: DbSession,
    principal: PlatformAuth,
):
    _maybe_reserve_package_ops(db, principal)
    return package_service.request_install(
        db,
        user=principal.user,
        project_id=project_id,
        package_name=payload.package_name,
        version=payload.version,
    )


@router.post(
    "/projects/{project_id}/packages",
    response_model=InstallJobResponse,
    status_code=202,
)
def add_project_package(
    project_id: int,
    payload: InstallPackageRequest,
    db: DbSession,
    principal: PlatformAuth,
):
    _maybe_reserve_package_ops(db, principal)
    return package_service.request_install(
        db,
        user=principal.user,
        project_id=project_id,
        package_name=payload.package_name,
        version=payload.version,
    )


@router.post(
    "/projects/{project_id}/dependencies/{package_name}/version",
    response_model=InstallJobResponse,
)
def change_version(
    project_id: int,
    package_name: str,
    payload: ChangeVersionRequest,
    db: DbSession,
    principal: PlatformAuth,
):
    _maybe_reserve_package_ops(db, principal)
    return package_service.change_dependency_version(
        db,
        user=principal.user,
        project_id=project_id,
        package_name=package_name,
        version=payload.version,
    )


@router.delete("/projects/{project_id}/dependencies/{package_name}", response_model=ProjectResponse)
def remove_dependency(
    project_id: int,
    package_name: str,
    db: DbSession,
    principal: PlatformAuth,
):
    _maybe_reserve_package_ops(db, principal)
    return package_service.remove_dependency(
        db,
        user=principal.user,
        project_id=project_id,
        package_name=package_name,
    )


@router.delete("/projects/{project_id}/packages/{package_name}", response_model=ProjectResponse)
def remove_project_package(
    project_id: int,
    package_name: str,
    db: DbSession,
    principal: PlatformAuth,
):
    _maybe_reserve_package_ops(db, principal)
    return package_service.remove_dependency(
        db,
        user=principal.user,
        project_id=project_id,
        package_name=package_name,
    )


@router.get("/projects/{project_id}/install-jobs/{job_id}", response_model=InstallJobResponse)
def install_job_status(project_id: int, job_id: int, db: DbSession, principal: PlatformAuth):
    job = package_service.get_install_job(db, user=principal.user, job_id=job_id)
    if job.project_id != project_id:
        raise HTTPException(status_code=404, detail="Install job not found")
    return job


@router.get("/package-jobs/{job_id}", response_model=InstallJobResponse)
def package_job_status(job_id: int, db: DbSession, principal: PlatformAuth):
    return package_service.get_install_job(db, user=principal.user, job_id=job_id)


@router.get("/projects/{project_id}/requirements.txt")
def export_requirements(project_id: int, db: DbSession, principal: PlatformAuth):
    data = package_service.export_requirements(
        db, user=principal.user, project_id=project_id
    )
    return PlainTextResponse(
        content=data["content"],
        media_type="text/plain",
        headers={
            "Content-Disposition": f'attachment; filename="{project_id}-requirements.txt"'
        },
    )


@router.get("/projects/{project_id}/requirements", response_model=RequirementsExportResponse)
def export_requirements_json(project_id: int, db: DbSession, principal: PlatformAuth):
    return package_service.export_requirements(
        db, user=principal.user, project_id=project_id
    )


# ---- Super Admin package controls ----

admin_router = APIRouter(prefix="/admin/packages", tags=["admin-packages"])


@admin_router.get("/stats", response_model=AdminPackageStatsResponse)
def admin_stats(db: DbSession, _: SuperAdmin):
    return package_service.admin_package_stats(db)


@admin_router.get("/catalogue", response_model=PackageSearchResponse)
def admin_catalogue(db: DbSession, _: SuperAdmin, q: Optional[str] = None):
    return package_service.search_packages(db, query=q, approved_only=False)


@admin_router.patch("/{package_id}/approval", response_model=PackageResponse)
def admin_approve_package(
    package_id: int,
    payload: AdminPackageApprovalRequest,
    db: DbSession,
    admin: SuperAdmin,
):
    pkg = package_service.admin_set_package_status(
        db,
        admin=admin,
        package_id=package_id,
        approval_status=payload.approval_status,
    )
    return {
        "id": pkg.id,
        "name": pkg.name,
        "normalized_name": pkg.normalized_name,
        "summary": pkg.summary,
        "description": pkg.description,
        "home_page": pkg.home_page,
        "approval_status": pkg.approval_status,
        "is_active": pkg.is_active,
        "pypi_project_url": pkg.pypi_project_url,
        "versions": [],
    }


@admin_router.patch("/versions/{version_id}/approval")
def admin_approve_version(
    version_id: int,
    payload: AdminPackageApprovalRequest,
    db: DbSession,
    admin: SuperAdmin,
):
    version = package_service.admin_set_version_status(
        db,
        admin=admin,
        version_id=version_id,
        approval_status=payload.approval_status,
    )
    return {
        "id": version.id,
        "version": version.version,
        "approval_status": version.approval_status,
        "is_yanked": version.is_yanked,
    }


@admin_router.get("/install-jobs")
def admin_jobs(
    db: DbSession,
    _: SuperAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return package_service.admin_list_install_jobs(db, page=page, page_size=page_size)
