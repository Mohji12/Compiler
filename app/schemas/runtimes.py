"""Schemas for Python runtime discovery (Standard / Enhanced)."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class RuntimeProfileItem(BaseModel):
    id: str
    name: str
    description: str = ""
    python_version: Optional[str] = None
    judge0_language_id: Optional[int] = None
    supports_packages: bool = False
    available: bool = False
    unavailable_reason: Optional[str] = None
    packages: Dict[str, str] = Field(default_factory=dict)
    cpu_time_limit_seconds: Optional[int] = None
    wall_time_limit_seconds: Optional[int] = None
    memory_limit_kb: Optional[int] = None
    max_processes: Optional[int] = None
    max_output_bytes: Optional[int] = None
    db_slug: Optional[str] = None
    analysis_python: Optional[str] = None
    analysis_site_packages: Optional[str] = None
    analysis_extra_paths: List[str] = Field(default_factory=list)
    execution_python: Optional[str] = None
    execution_kind: Optional[str] = None

    model_config = {"extra": "allow"}


class RuntimeListResponse(BaseModel):
    items: List[RuntimeProfileItem]
    default_runtime_id: str
    enhanced_execution_enabled: bool
    judge0_available: bool = False
    enhanced_available: bool = False
    notes: List[str] = Field(default_factory=list)
    service_message: Optional[str] = None
