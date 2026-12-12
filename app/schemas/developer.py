"""Developer API schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DeveloperExecuteRequest(BaseModel):
    language_id: int = Field(..., ge=1)
    source_code: str = Field(..., min_length=1, max_length=200000)
    stdin: str = Field(default="", max_length=50000)
    runtime_id: Optional[str] = Field(
        default=None,
        description="python-standard | python-enhanced (optional)",
    )
    project_id: Optional[int] = Field(
        default=None,
        description="Optional project for Enhanced dependency validation",
    )


class DeveloperExecuteResponse(BaseModel):
    id: str
    token: Optional[str] = None
    status_id: Optional[int] = None
    status: Optional[str] = None
    output: Optional[str] = None
    error: Optional[str] = None
    compile_output: Optional[str] = None
    execution_time: Optional[float] = None
    memory_kb: Optional[int] = None
    runtime_id: Optional[str] = None


class DeveloperSubmissionCreatedResponse(BaseModel):
    id: str
    token: str


class DeveloperSubmissionResultResponse(DeveloperExecuteResponse):
    language_id: Optional[int] = None
    created_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class UsageBucket(BaseModel):
    period: str
    used: int
    limit: int
    remaining: int


class FeatureUsageBlock(BaseModel):
    rate_limit_per_minute: int
    daily: UsageBucket
    monthly: UsageBucket
    lsp_sessions_daily: Optional[int] = None


class UsageResponse(BaseModel):
    client_id: int
    rate_limit_per_minute: int
    daily: UsageBucket
    monthly: UsageBucket
    intellisense: Optional[FeatureUsageBlock] = None
    package_ops: Optional[FeatureUsageBlock] = None


class QuotaResponse(UsageResponse):
    pass
