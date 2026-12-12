"""
Pydantic schemas for code execution API requests and responses.
"""
from typing import Optional
from pydantic import BaseModel, Field


class ExecuteRequest(BaseModel):
    """Schema for code execution request."""

    language_id: int = Field(
        ...,
        description="Programming language ID (from /api/v1/languages)",
        examples=[71]
    )
    source_code: str = Field(
        ...,
        description="Source code to execute (plain text, will be Base64 encoded)",
        examples=["print(10 + 20)"]
    )
    stdin: str = Field(
        default="",
        description="Standard input for the program (plain text, will be Base64 encoded)",
        examples=[""]
    )
    runtime_id: Optional[str] = Field(
        default=None,
        description=(
            "Optional execution profile: python-standard (Judge0) or "
            "python-enhanced (isolated approved packages). Omit for standard/Judge0."
        ),
        examples=["python-standard", "python-enhanced"],
    )
    project_id: Optional[int] = Field(
        default=None,
        description="Optional Python project id — validates locked deps for python-enhanced",
    )


class ExecuteResponse(BaseModel):
    """Schema for code execution response."""

    token: str = Field(..., description="Submission token")
    status_id: int = Field(..., description="Execution status ID")
    status: str = Field(..., description="Execution status description")
    output: str = Field(default="", description="Standard output (decoded)")
    error: Optional[str] = Field(default=None, description="Runtime error message (decoded)")
    compile_output: Optional[str] = Field(default=None, description="Compilation output (decoded)")
    execution_time: Optional[float] = Field(default=None, description="Execution time in seconds")
    memory_kb: Optional[int] = Field(default=None, description="Memory usage in kilobytes")
    runtime_id: Optional[str] = Field(
        default=None,
        description="Runtime profile used for this execution",
    )


class SubmissionResponse(BaseModel):
    """Schema for asynchronous submission response."""

    token: str = Field(..., description="Submission token for later retrieval")


class SubmissionResultResponse(BaseModel):
    """Schema for submission result retrieval response."""

    token: str = Field(..., description="Submission token")
    status_id: int = Field(..., description="Execution status ID")
    status: str = Field(..., description="Execution status description")
    output: str = Field(default="", description="Standard output (decoded)")
    error: Optional[str] = Field(default=None, description="Runtime error message (decoded)")
    compile_output: Optional[str] = Field(default=None, description="Compilation output (decoded)")
    execution_time: Optional[float] = Field(default=None, description="Execution time in seconds")
    memory_kb: Optional[int] = Field(default=None, description="Memory usage in kilobytes")
