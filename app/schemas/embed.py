"""Pydantic schemas for embed configurations and sessions."""

from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field, field_validator


def _sanitize_text(value: str, *, max_len: int = 500) -> str:
    cleaned = (value or "").replace("\x00", "").strip()
    # Strip obvious HTML/script tags for branding fields
    for tag in ("<script", "</script", "<iframe", "javascript:"):
        if tag in cleaned.lower():
            raise ValueError("Unsafe content rejected")
    return cleaned[:max_len]


class EmbedOriginCreate(BaseModel):
    origin: str = Field(..., min_length=8, max_length=300)

    @field_validator("origin")
    @classmethod
    def validate_origin(cls, v: str) -> str:
        from app.services.embed_service import normalize_origin

        return normalize_origin(v)


class EmbedOriginResponse(BaseModel):
    id: int
    origin: str
    is_active: bool
    is_localhost: bool

    model_config = {"from_attributes": True}


class EmbedConfigCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    title: str = Field(default="Code Editor", max_length=160)
    theme: str = Field(default="dark", pattern="^(dark|light)$")
    accent_color: str = Field(default="#3b82f6", max_length=20)
    logo_url: Optional[str] = Field(default=None, max_length=500)
    default_language_id: int = Field(default=71, ge=1)
    default_runtime_id: Optional[str] = Field(default=None, max_length=64)
    default_source_code: str = Field(default="print('Hello from embed')\n")
    allowed_language_ids: Optional[List[int]] = None
    session_ttl_seconds: int = Field(default=900, ge=60, le=86400)
    enable_stdin: bool = True
    enable_output: bool = True
    enable_packages: bool = False
    enable_intellisense: bool = True
    enable_branding: bool = True
    read_only: bool = False
    show_run_button: bool = True
    editor_height_px: int = Field(default=420, ge=200, le=2000)
    font_size: int = Field(default=14, ge=10, le=28)
    daily_execution_limit: Optional[int] = Field(default=None, ge=1)
    origins: List[EmbedOriginCreate] = Field(default_factory=list)

    @field_validator("title", "name", "accent_color")
    @classmethod
    def clean_text(cls, v: str) -> str:
        return _sanitize_text(v, max_len=160)

    @field_validator("logo_url")
    @classmethod
    def clean_logo(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return None
        cleaned = _sanitize_text(v, max_len=500)
        if not (cleaned.startswith("https://") or cleaned.startswith("http://localhost")):
            raise ValueError("logo_url must be https:// or http://localhost")
        return cleaned


class EmbedConfigUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=120)
    title: Optional[str] = Field(default=None, max_length=160)
    theme: Optional[str] = Field(default=None, pattern="^(dark|light)$")
    accent_color: Optional[str] = None
    logo_url: Optional[str] = None
    default_language_id: Optional[int] = None
    default_runtime_id: Optional[str] = None
    default_source_code: Optional[str] = None
    allowed_language_ids: Optional[List[int]] = None
    session_ttl_seconds: Optional[int] = Field(default=None, ge=60, le=86400)
    enable_stdin: Optional[bool] = None
    enable_output: Optional[bool] = None
    enable_packages: Optional[bool] = None
    enable_intellisense: Optional[bool] = None
    enable_branding: Optional[bool] = None
    read_only: Optional[bool] = None
    show_run_button: Optional[bool] = None
    editor_height_px: Optional[int] = None
    font_size: Optional[int] = None
    daily_execution_limit: Optional[int] = None
    is_active: Optional[bool] = None


class EmbedConfigResponse(BaseModel):
    id: int
    public_id: str
    client_id: int
    name: str
    is_active: bool
    title: str
    theme: str
    accent_color: str
    logo_url: Optional[str]
    default_language_id: int
    default_runtime_id: Optional[str]
    default_source_code: str
    allowed_language_ids: Optional[List[int]]
    session_ttl_seconds: int
    enable_stdin: bool
    enable_output: bool
    enable_packages: bool
    enable_intellisense: bool
    enable_branding: bool
    read_only: bool
    show_run_button: bool
    editor_height_px: int
    font_size: int
    daily_execution_limit: Optional[int]
    origins: List[EmbedOriginResponse] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class EmbedSessionCreate(BaseModel):
    """Created by customer backend using X-API-Key."""

    public_id: str = Field(..., description="Embed configuration public_id")
    origin: str = Field(..., description="Exact browser origin that will host the iframe")
    external_user_id: Optional[str] = Field(default=None, max_length=120)
    ttl_seconds: Optional[int] = Field(default=None, ge=60, le=86400)


class EmbedSessionResponse(BaseModel):
    session_token: str
    expires_at: datetime
    public_id: str
    authorized_origin: str
    iframe_url: str
    frame_ancestors: List[str]


class EmbedSessionStatus(BaseModel):
    active: bool
    expires_at: Optional[datetime] = None
    authorized_origin: Optional[str] = None
    public_id: Optional[str] = None
    revoked: bool = False


class EmbedPublicConfig(BaseModel):
    """Safe branding/config exposed to the widget (no secrets)."""

    public_id: str
    title: str
    theme: str
    accent_color: str
    logo_url: Optional[str]
    default_language_id: int
    default_runtime_id: Optional[str]
    default_source_code: str
    allowed_language_ids: Optional[List[int]]
    enable_stdin: bool
    enable_output: bool
    enable_packages: bool
    enable_intellisense: bool
    enable_branding: bool
    read_only: bool
    show_run_button: bool
    editor_height_px: int
    font_size: int


class EmbedExecuteRequest(BaseModel):
    language_id: int = Field(..., ge=1)
    source_code: str = Field(..., min_length=1)
    stdin: str = ""
    runtime_id: Optional[str] = None
