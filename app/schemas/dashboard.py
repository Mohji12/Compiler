"""Dashboard analytics schemas for authenticated developers."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class DashboardKpis(BaseModel):
    total_executions: int
    successful_executions: int
    failed_executions: int
    success_rate: float
    average_execution_time: Optional[float] = None
    total_memory_kb: Optional[int] = None
    active_api_keys: int
    revoked_api_keys: int
    total_api_keys: int
    applications_count: int
    monthly_used: int
    monthly_limit: int
    monthly_remaining: int
    daily_used: int
    daily_limit: int
    daily_remaining: int
    rate_limit_per_minute: int


class TimeSeriesPoint(BaseModel):
    date: str
    total: int
    successful: int
    failed: int


class LanguageShare(BaseModel):
    language_id: int
    language_name: Optional[str] = None
    count: int


class ApplicationUsage(BaseModel):
    client_id: int
    client_name: str
    executions: int


class ApiKeyUsage(BaseModel):
    api_key_id: Optional[int] = None
    key_prefix: Optional[str] = None
    key_name: Optional[str] = None
    executions: int


class DashboardOverviewResponse(BaseModel):
    kpis: DashboardKpis
    activity: List[TimeSeriesPoint]
    languages: List[LanguageShare]
    recent_executions: List["ExecutionLogItem"]
    health: dict


class DashboardAnalyticsResponse(BaseModel):
    activity: List[TimeSeriesPoint]
    languages: List[LanguageShare]
    by_application: List[ApplicationUsage]
    by_api_key: List[ApiKeyUsage]
    status_distribution: List[dict]
    average_execution_time_trend: List[dict]


class ExecutionLogItem(BaseModel):
    id: int
    submission_id: Optional[str] = None
    client_id: int
    client_name: Optional[str] = None
    api_key_id: Optional[int] = None
    api_key_prefix: Optional[str] = None
    language_id: int
    status_id: Optional[int] = None
    status: Optional[str] = None
    execution_time: Optional[float] = None
    memory_kb: Optional[int] = None
    success: bool
    requested_at: datetime


class ExecutionLogListResponse(BaseModel):
    items: List[ExecutionLogItem]
    total: int
    page: int
    page_size: int


class PlanResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    daily_execution_limit: int
    monthly_execution_limit: int
    rate_limit_per_minute: int
    is_active: bool

    model_config = {"from_attributes": True}


class ClientUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)


DashboardOverviewResponse.model_rebuild()
