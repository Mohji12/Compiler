"""Typed request/response models for btcCode Studio APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Language(APIModel):
    id: int
    name: str


class RuntimeProfile(APIModel):
    id: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    language_id: Optional[int] = None
    available: Optional[bool] = None
    unavailable_reason: Optional[str] = None
    packages: Optional[dict[str, Any]] = None


class RuntimeCatalog(APIModel):
    items: List[RuntimeProfile] = []
    default_runtime_id: Optional[str] = None
    enhanced_execution_enabled: Optional[bool] = None
    judge0_available: Optional[bool] = None
    enhanced_available: Optional[bool] = None
    notes: List[str] = []
    service_message: Optional[str] = None


class HealthStatus(APIModel):
    backend_status: Optional[str] = None
    judge0_status: Optional[str] = None
    languages_count: Optional[int] = None


class ExecuteRequest(APIModel):
    language_id: int = Field(..., ge=1)
    source_code: str = Field(..., min_length=1)
    stdin: str = ""
    runtime_id: Optional[str] = None
    project_id: Optional[int] = None


class ExecuteResult(APIModel):
    id: Optional[str] = None
    token: Optional[str] = None
    status_id: Optional[int] = None
    status: Optional[str] = None
    output: Optional[str] = None
    error: Optional[str] = None
    compile_output: Optional[str] = None
    execution_time: Optional[float] = None
    memory_kb: Optional[int] = None
    language_id: Optional[int] = None
    runtime_id: Optional[str] = None
    created_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class SubmissionCreated(APIModel):
    id: str
    token: str


class UsageBucket(APIModel):
    period: str
    used: int
    limit: int
    remaining: int


class FeatureUsage(APIModel):
    rate_limit_per_minute: int
    daily: UsageBucket
    monthly: UsageBucket
    lsp_sessions_daily: Optional[int] = None


class UsageSnapshot(APIModel):
    client_id: int
    rate_limit_per_minute: int
    daily: UsageBucket
    monthly: UsageBucket
    intellisense: Optional[FeatureUsage] = None
    package_ops: Optional[FeatureUsage] = None


class PackageVersionInfo(APIModel):
    id: Optional[int] = None
    version: str
    requires_python: Optional[str] = None
    approval_status: Optional[str] = None
    is_yanked: Optional[bool] = None


class PackageSearchItem(APIModel):
    id: int
    name: str
    normalized_name: Optional[str] = None
    summary: Optional[str] = None
    approval_status: Optional[str] = None
    is_active: Optional[bool] = None


class PackageSearchResult(APIModel):
    items: List[PackageSearchItem] = []
    total: int = 0


class PackageVersionsResult(APIModel):
    name: str
    normalized_name: Optional[str] = None
    versions: List[PackageVersionInfo] = []


class ProjectDependency(APIModel):
    id: Optional[int] = None
    package_id: Optional[int] = None
    package_name: Optional[str] = None
    package_version_id: Optional[int] = None
    requested_version: Optional[str] = None
    locked_version: Optional[str] = None
    runtime_ready: Optional[bool] = None
    status: Optional[str] = None
    summary: Optional[str] = None


class Project(APIModel):
    id: int
    name: str
    slug: Optional[str] = None
    description: Optional[str] = None
    python_version: Optional[str] = None
    judge0_language_id: Optional[int] = None
    source_code: Optional[str] = None
    lockfile_json: Optional[dict[str, Any]] = None
    is_active: Optional[bool] = None
    dependencies: List[ProjectDependency] = []
    dependency_count: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ProjectList(APIModel):
    items: List[Project] = []
    total: int = 0


class InstallJob(APIModel):
    id: int
    project_id: int
    package_id: Optional[int] = None
    package_version_id: Optional[int] = None
    action: Optional[str] = None
    status: str
    message: Optional[str] = None
    details: Optional[dict[str, Any]] = None
    runtime_ready: bool = False
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class CompletionItem(APIModel):
    label: str
    kind: Optional[int] = None
    detail: Optional[str] = None
    documentation: Optional[str] = None
    insert_text: Optional[str] = None


class CompletionResult(APIModel):
    items: List[CompletionItem] = []
    is_incomplete: bool = False

    @property
    def suggestions(self) -> List[CompletionItem]:
        """Alias for documentation-friendly access."""
        return self.items


class HoverResult(APIModel):
    contents: Optional[str] = None
    range: Optional[dict[str, Any]] = None


class SignatureParameter(APIModel):
    label: str
    documentation: Optional[str] = None


class SignatureInformation(APIModel):
    label: str
    documentation: Optional[str] = None
    parameters: List[SignatureParameter] = []


class SignatureResult(APIModel):
    signatures: List[SignatureInformation] = []
    active_signature: int = 0
    active_parameter: int = 0


class DiagnosticItem(APIModel):
    severity: int
    message: str
    line: int
    column: int
    end_line: Optional[int] = None
    end_column: Optional[int] = None
    source: Optional[str] = None
    code: Optional[str] = None


class DiagnosticsResult(APIModel):
    diagnostics: List[DiagnosticItem] = []


class DefinitionLocation(APIModel):
    uri: str
    line: int
    character: int
    end_line: Optional[int] = None
    end_character: Optional[int] = None


class DefinitionResult(APIModel):
    locations: List[DefinitionLocation] = []


class IntelliSenseTicket(APIModel):
    ticket: str
    expires_in: int
    project_id: int
    ws_path: str
    pyright_available: bool
