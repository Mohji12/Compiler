"""Authenticated developer dashboard analytics endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession
from app.schemas.dashboard import (
    ClientUpdateRequest,
    DashboardAnalyticsResponse,
    DashboardOverviewResponse,
    ExecutionLogListResponse,
    PlanResponse,
)
from app.schemas.client import ClientResponse
from app.services.client_service import get_client_for_user
from app.services.dashboard_service import (
    build_analytics,
    build_overview,
    list_executions,
    list_plans,
)
from fastapi import HTTPException, status

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/overview", response_model=DashboardOverviewResponse)
async def dashboard_overview(db: DbSession, current_user: CurrentUser):
    return await build_overview(db, current_user)


@router.get("/dashboard/analytics", response_model=DashboardAnalyticsResponse)
def dashboard_analytics(
    db: DbSession,
    current_user: CurrentUser,
    days: int = Query(default=30, ge=7, le=90),
):
    return build_analytics(db, current_user, days=days)


@router.get("/dashboard/executions", response_model=ExecutionLogListResponse)
def dashboard_executions(
    db: DbSession,
    current_user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    client_id: Optional[int] = None,
    language_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
):
    return list_executions(
        db,
        current_user,
        page=page,
        page_size=page_size,
        client_id=client_id,
        language_id=language_id,
        status=status,
        search=search,
    )


@router.get("/plans", response_model=List[PlanResponse])
def get_plans(db: DbSession, current_user: CurrentUser):
    return list_plans(db)


@router.patch("/clients/{client_id}", response_model=ClientResponse)
def update_client(
    client_id: int,
    payload: ClientUpdateRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    client = get_client_for_user(db, current_user, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    if payload.name is not None:
        client.name = payload.name.strip()
    if payload.description is not None:
        client.description = payload.description
    db.add(client)
    db.commit()
    db.refresh(client)
    return client
