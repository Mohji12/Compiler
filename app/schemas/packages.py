"""Schemas for Python package catalogue and projects."""

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field


class RuntimeEnvironmentResponse(BaseModel):
    id: int
    name: str
    slug: str
    profile: str
    python_version: str
    judge0_language_id: Optional[int] = None
    execution_enabled: bool
    description: Optional[str] = None
    preinstalled_packages: Optional[dict[str, Any]] = None
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


class PackageVersionResponse(BaseModel):
    id: int
    version: str
    requires_python: Optional[str] = None
    approval_status: str
    is_yanked: bool
    wheel_filename: Optional[str] = None
    wheel_size_bytes: Optional[int] = None
    os_compatibility: Optional[str] = None
    dependencies_json: Optional[dict[str, Any]] = None
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


class PackageResponse(BaseModel):
    id: int
    name: str
    normalized_name: str
    import_name: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    home_page: Optional[str] = None
    approval_status: str
    is_active: bool
    pypi_project_url: Optional[str] = None
    versions: List[PackageVersionResponse] = Field(default_factory=list)
    catalogue_available: bool = True
    runtime_preinstalled: bool = False
    baked_version: Optional[str] = None
    analysis_available: bool = False
    execution_available: bool = False
    detail: Optional[str] = None

    model_config = {"from_attributes": True}


class PackageSearchResponse(BaseModel):
    items: List[PackageResponse]
    total: int


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    python_version: str = Field(default="3.11.11", max_length=32)
    source_code: Optional[str] = None


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    source_code: Optional[str] = None
    python_version: Optional[str] = Field(default=None, max_length=32)


class ProjectDependencyResponse(BaseModel):
    id: int
    package_id: int
    package_name: str
    package_version_id: int
    requested_version: str
    locked_version: str
    runtime_ready: bool
    status: str
    summary: Optional[str] = None
    analysis_available: bool = False
    execution_available: bool = False
    installation_status: str = "prepared"
    runtime_preinstalled: bool = False
    import_name: Optional[str] = None
    compatibility: Optional[str] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    python_version: str
    judge0_language_id: int
    runtime_environment_id: Optional[int] = None
    runtime_execution_enabled: bool = False
    source_code: Optional[str] = None
    lockfile_json: Optional[dict[str, Any]] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    dependencies: List[ProjectDependencyResponse] = Field(default_factory=list)
    dependency_count: int = 0


class ProjectListResponse(BaseModel):
    items: List[ProjectResponse]
    total: int


class InstallPackageRequest(BaseModel):
    package_name: str = Field(min_length=1, max_length=120)
    version: Optional[str] = Field(default=None, max_length=64)


class ChangeVersionRequest(BaseModel):
    version: str = Field(min_length=1, max_length=64)


class InstallJobResponse(BaseModel):
    id: int
    project_id: int
    package_id: Optional[int] = None
    package_version_id: Optional[int] = None
    action: str
    status: str
    message: Optional[str] = None
    details: Optional[dict[str, Any]] = None
    runtime_ready: bool
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RequirementsExportResponse(BaseModel):
    project_id: int
    content: str


class PreinstalledPackageResponse(BaseModel):
    name: str
    normalized_name: str
    version: str
    import_name: str
    summary: Optional[str] = None
    description: Optional[str] = None
    catalogue_available: bool = True
    runtime_preinstalled: bool = True
    analysis_available: bool = False
    execution_available: bool = False
    analysis_verified_on_disk: Optional[bool] = None
    locked: bool = False
    status: str = "preinstalled"
    detail: Optional[str] = None


class RuntimeCompatResponse(BaseModel):
    python_versions: List[str]
    judge0_language_id: int
    standard_execution_enabled: bool
    enhanced_execution_enabled: bool
    dynamic_install_enabled: bool
    notes: List[str]
    runtimes: List[RuntimeEnvironmentResponse]
    preinstalled_packages: List[PreinstalledPackageResponse] = Field(default_factory=list)
    analysis_environment: Optional[dict[str, Any]] = None


class AdminPackageApprovalRequest(BaseModel):
    approval_status: str = Field(pattern="^(approved|blocked|pending)$")


class AdminPackageStatsResponse(BaseModel):
    total_packages: int
    approved_packages: int
    pending_packages: int
    blocked_packages: int
    total_versions: int
    approved_versions: int
    pending_versions: int
    blocked_versions: int
    total_projects: int
    total_dependencies: int
    install_jobs_total: int
    install_jobs_failed: int
    install_jobs_succeeded: int
    cache_entries: int
    cache_bytes_available: int
    dependency_service_health: str
    enhanced_runtime_enabled: bool
