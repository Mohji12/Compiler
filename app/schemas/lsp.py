"""LSP / IntelliSense API schemas."""

from typing import Any, List, Optional

from pydantic import BaseModel, Field


class LspTicketRequest(BaseModel):
    project_id: int = Field(ge=1)


class LspTicketResponse(BaseModel):
    ticket: str
    expires_in: int
    project_id: int
    ws_path: str
    pyright_available: bool
    python_version: Optional[str] = None
    shared_analysis: Optional[bool] = None


class LspStatusResponse(BaseModel):
    enabled: bool
    pyright_available: bool
    active_sessions: int
    max_sessions_per_user: int
    max_document_bytes: int
    notes: List[str]
    shared_analysis: Optional[bool] = None
    shared_site_packages: List[str] = Field(default_factory=list)
    enhanced_python_version: Optional[str] = None
    standard_python_version: Optional[str] = None
    environment: Optional[dict[str, Any]] = None

    model_config = {"extra": "allow"}


class LspRefreshResponse(BaseModel):
    ok: bool
    message: str
    installed: List[str] = []
    failed: List[str] = []
    detail: Optional[str] = None
    workspace: Optional[str] = None
    shared_covered: List[str] = Field(default_factory=list)
    python_version: Optional[str] = None
    shared_analysis: Optional[bool] = None
