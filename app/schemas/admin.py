"""Super Admin API schemas. Never include secrets."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class AdminOverviewResponse(BaseModel):
    total_developers: int
    active_developers: int
    suspended_developers: int
    total_applications: int
    active_applications: int
    total_api_keys: int
    active_api_keys: int
    revoked_api_keys: int
    total_executions: int
    successful_executions: int
    failed_executions: int
    success_rate: float
    health: dict


class AdminDeveloperItem(BaseModel):
    id: int
    email: EmailStr
    full_name: Optional[str] = None
    is_active: bool
    is_superuser: bool
    created_at: datetime
    applications_count: int
    executions_30d: int
    plan_name: Optional[str] = None


class AdminDeveloperListResponse(BaseModel):
    items: List[AdminDeveloperItem]
    total: int
    page: int
    page_size: int


class AdminActivationRequest(BaseModel):
    is_active: bool


class AdminApplicationItem(BaseModel):
    id: int
    name: str
    slug: str
    is_active: bool
    owner_user_id: int
    owner_email: Optional[str] = None
    daily_execution_limit: Optional[int] = None
    monthly_execution_limit: Optional[int] = None
    rate_limit_per_minute: Optional[int] = None
    api_keys_count: int
    created_at: datetime


class AdminApplicationListResponse(BaseModel):
    items: List[AdminApplicationItem]
    total: int
    page: int
    page_size: int


class AdminQuotaUpdateRequest(BaseModel):
    daily_execution_limit: Optional[int] = Field(default=None, ge=0)
    monthly_execution_limit: Optional[int] = Field(default=None, ge=0)
    rate_limit_per_minute: Optional[int] = Field(default=None, ge=0)


class AdminApiKeyItem(BaseModel):
    id: int
    name: str
    key_prefix: str
    masked_key: str
    client_id: int
    client_name: Optional[str] = None
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    created_at: datetime
    is_active: bool


class AdminApiKeyListResponse(BaseModel):
    items: List[AdminApiKeyItem]
    total: int
    page: int
    page_size: int


class AdminExecutionItem(BaseModel):
    id: int
    submission_id: Optional[str] = None
    client_id: int
    client_name: Optional[str] = None
    language_id: int
    status: Optional[str] = None
    status_id: Optional[int] = None
    execution_time: Optional[float] = None
    memory_kb: Optional[int] = None
    success: bool
    requested_at: datetime


class AdminExecutionListResponse(BaseModel):
    items: List[AdminExecutionItem]
    total: int
    page: int
    page_size: int


class AdminPlanCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    daily_execution_limit: int = Field(ge=0)
    monthly_execution_limit: int = Field(ge=0)
    rate_limit_per_minute: int = Field(ge=0)
    is_active: bool = True


class AdminPlanUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    daily_execution_limit: Optional[int] = Field(default=None, ge=0)
    monthly_execution_limit: Optional[int] = Field(default=None, ge=0)
    rate_limit_per_minute: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class AdminPlanResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    daily_execution_limit: int
    monthly_execution_limit: int
    rate_limit_per_minute: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AdminAuditItem(BaseModel):
    id: int
    actor_user_id: Optional[int] = None
    actor_email: Optional[str] = None
    client_id: Optional[int] = None
    action: str
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    details: Optional[dict] = None
    ip_address: Optional[str] = None
    created_at: datetime


class AdminAuditListResponse(BaseModel):
    items: List[AdminAuditItem]
    total: int
    page: int
    page_size: int


class AdminInfrastructureResponse(BaseModel):
    backend: str
    judge0: str
    database: str
    workers: str
    details: dict
