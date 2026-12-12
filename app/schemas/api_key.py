"""API key management schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    expires_at: Optional[datetime] = None


class ApiKeyRotateRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=120)
    expires_at: Optional[datetime] = None


class ApiKeyResponse(BaseModel):
    id: int
    client_id: int
    name: str
    key_prefix: str
    masked_key: str
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    created_at: datetime
    is_active: bool

    model_config = {"from_attributes": True}


class ApiKeyCreatedResponse(ApiKeyResponse):
    api_key: str = Field(description="Full API key — shown only once at creation")
