"""REST IntelliSense request/response schemas."""

from typing import Any, List, Optional

from pydantic import BaseModel, Field


class IntelliSenseBaseRequest(BaseModel):
    source_code: str = Field(..., min_length=1, max_length=500_000)
    language: str = Field(default="python")
    project_id: int = Field(..., ge=1)
    filename: str = Field(default="main.py", max_length=255)
    line: int = Field(..., ge=0, description="0-based LSP line")
    character: int = Field(..., ge=0, description="0-based LSP character")
    document_version: int = Field(default=1, ge=1)


class CompletionRequest(IntelliSenseBaseRequest):
    trigger_character: Optional[str] = None


class HoverRequest(IntelliSenseBaseRequest):
    pass


class SignatureRequest(IntelliSenseBaseRequest):
    pass


class DiagnosticsRequest(BaseModel):
    source_code: str = Field(..., min_length=1, max_length=500_000)
    language: str = Field(default="python")
    project_id: int = Field(..., ge=1)
    filename: str = Field(default="main.py", max_length=255)
    document_version: int = Field(default=1, ge=1)


class DefinitionRequest(IntelliSenseBaseRequest):
    pass


class CompletionItem(BaseModel):
    label: str
    kind: Optional[int] = None
    detail: Optional[str] = None
    documentation: Optional[str] = None
    insert_text: Optional[str] = None


class CompletionResponse(BaseModel):
    items: List[CompletionItem]
    is_incomplete: bool = False


class HoverResponse(BaseModel):
    contents: Optional[str] = None
    range: Optional[dict[str, Any]] = None


class SignatureParameter(BaseModel):
    label: str
    documentation: Optional[str] = None


class SignatureInformation(BaseModel):
    label: str
    documentation: Optional[str] = None
    parameters: List[SignatureParameter] = []


class SignatureResponse(BaseModel):
    signatures: List[SignatureInformation] = []
    active_signature: int = 0
    active_parameter: int = 0


class DiagnosticItem(BaseModel):
    severity: int
    message: str
    line: int
    column: int
    end_line: Optional[int] = None
    end_column: Optional[int] = None
    source: Optional[str] = "pyright"
    code: Optional[str] = None


class DiagnosticsResponse(BaseModel):
    diagnostics: List[DiagnosticItem]


class DefinitionLocation(BaseModel):
    uri: str
    line: int
    character: int
    end_line: Optional[int] = None
    end_character: Optional[int] = None


class DefinitionResponse(BaseModel):
    locations: List[DefinitionLocation] = []


class IntelliSenseTicketRequest(BaseModel):
    project_id: int = Field(..., ge=1)


class IntelliSenseTicketResponse(BaseModel):
    ticket: str
    expires_in: int
    project_id: int
    ws_path: str
    pyright_available: bool
