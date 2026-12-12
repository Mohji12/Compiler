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


class LspStatusResponse(BaseModel):
    enabled: bool
    pyright_available: bool
    active_sessions: int
    max_sessions_per_user: int
    max_document_bytes: int
    notes: List[str]


class LspRefreshResponse(BaseModel):
    ok: bool
    message: str
    installed: List[str] = []
    failed: List[str] = []
    detail: Optional[str] = None
    workspace: Optional[str] = None
