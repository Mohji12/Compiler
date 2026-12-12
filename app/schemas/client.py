"""Client management schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ClientCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    slug: Optional[str] = Field(default=None, max_length=140)


class ClientResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    is_active: bool
    owner_user_id: int
    daily_execution_limit: Optional[int] = None
    monthly_execution_limit: Optional[int] = None
    rate_limit_per_minute: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
