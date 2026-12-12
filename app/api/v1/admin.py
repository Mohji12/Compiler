"""Super Admin API endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Query, Request

from app.core.deps import DbSession, SuperAdmin
from app.schemas.admin import (
    AdminActivationRequest,
    AdminApiKeyListResponse,
    AdminApplicationItem,
    AdminApplicationListResponse,
    AdminAuditListResponse,
    AdminDeveloperListResponse,
    AdminExecutionListResponse,
    AdminInfrastructureResponse,
    AdminOverviewResponse,
    AdminPlanCreateRequest,
    AdminPlanResponse,
    AdminPlanUpdateRequest,
    AdminQuotaUpdateRequest,
)
from app.schemas.auth import UserResponse
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverviewResponse)
async def overview(db: DbSession, _: SuperAdmin):
    data = admin_service.admin_overview(db)
    infra = await admin_service.admin_infrastructure()
    data["health"] = {
        "backend": infra["backend"],
        "judge0": infra["judge0"],
        "database": infra["database"],
        "workers": infra["workers"],
    }
    return data


@router.get("/infrastructure", response_model=AdminInfrastructureResponse)
async def infrastructure(_: SuperAdmin):
    return await admin_service.admin_infrastructure()


@router.get("/developers", response_model=AdminDeveloperListResponse)
def developers(
    db: DbSession,
    _: SuperAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
):
    return admin_service.list_developers(
        db,
        page=page,
        page_size=page_size,
        search=search,
        is_active=is_active,
    )


@router.patch("/developers/{user_id}/activation", response_model=UserResponse)
def developer_activation(
    user_id: int,
    payload: AdminActivationRequest,
    db: DbSession,
    admin: SuperAdmin,
):
    return admin_service.set_developer_active(
        db,
        admin=admin,
        user_id=user_id,
        is_active=payload.is_active,
    )


@router.get("/applications", response_model=AdminApplicationListResponse)
def applications(
    db: DbSession,
    _: SuperAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
):
    return admin_service.list_applications_admin(
        db,
        page=page,
        page_size=page_size,
        search=search,
        is_active=is_active,
    )


@router.patch("/applications/{client_id}/activation", response_model=AdminApplicationItem)
def application_activation(
    client_id: int,
    payload: AdminActivationRequest,
    db: DbSession,
    admin: SuperAdmin,
):
    client = admin_service.set_application_active_admin(
        db,
        admin=admin,
        client_id=client_id,
        is_active=payload.is_active,
    )
    listed = admin_service.list_applications_admin(db, page=1, page_size=1, search=client.slug)
    return listed["items"][0]


@router.patch("/applications/{client_id}/quota", response_model=AdminApplicationItem)
def application_quota(
    client_id: int,
    payload: AdminQuotaUpdateRequest,
    db: DbSession,
    admin: SuperAdmin,
):
    client = admin_service.update_application_quota(
        db,
        admin=admin,
        client_id=client_id,
        daily_execution_limit=payload.daily_execution_limit,
        monthly_execution_limit=payload.monthly_execution_limit,
        rate_limit_per_minute=payload.rate_limit_per_minute,
    )
    listed = admin_service.list_applications_admin(db, page=1, page_size=1, search=client.slug)
    return listed["items"][0]


@router.get("/api-keys", response_model=AdminApiKeyListResponse)
def api_keys(
    db: DbSession,
    _: SuperAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
):
    return admin_service.list_api_keys_admin(
        db,
        page=page,
        page_size=page_size,
        search=search,
    )


@router.post("/api-keys/{api_key_id}/revoke")
def revoke_key(api_key_id: int, db: DbSession, admin: SuperAdmin):
    key = admin_service.revoke_api_key_admin(db, admin=admin, api_key_id=api_key_id)
    return {
        "id": key.id,
        "masked_key": key.masked_key,
        "revoked_at": key.revoked_at,
        "is_active": key.is_active,
    }


@router.get("/executions", response_model=AdminExecutionListResponse)
def executions(
    db: DbSession,
    _: SuperAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    status: Optional[str] = None,
    success: Optional[bool] = None,
):
    return admin_service.list_executions_admin(
        db,
        page=page,
        page_size=page_size,
        search=search,
        status_filter=status,
        success=success,
    )


@router.get("/plans", response_model=List[AdminPlanResponse])
def plans(db: DbSession, _: SuperAdmin):
    return admin_service.list_plans_admin(db)


@router.post("/plans", response_model=AdminPlanResponse, status_code=201)
def create_plan(payload: AdminPlanCreateRequest, db: DbSession, admin: SuperAdmin):
    return admin_service.create_plan(db, admin=admin, payload=payload.model_dump())


@router.patch("/plans/{plan_id}", response_model=AdminPlanResponse)
def update_plan(
    plan_id: int,
    payload: AdminPlanUpdateRequest,
    db: DbSession,
    admin: SuperAdmin,
):
    return admin_service.update_plan(
        db,
        admin=admin,
        plan_id=plan_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.get("/audit-logs", response_model=AdminAuditListResponse)
def audit_logs(
    db: DbSession,
    _: SuperAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
):
    return admin_service.list_audit_logs(
        db,
        page=page,
        page_size=page_size,
        search=search,
    )
