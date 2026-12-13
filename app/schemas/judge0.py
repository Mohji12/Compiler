"""
Pydantic schemas for Judge0 API requests and responses.
"""
from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class Judge0Language(BaseModel):
    """Schema for Judge0 language information."""

    id: int = Field(..., description="Language ID")
    name: str = Field(..., description="Language name")
    # Optional extensions (backward compatible — older clients ignore these)
    available: bool = Field(
        default=True,
        description="Whether this language can be executed right now",
    )
    unavailable_reason: Optional[str] = Field(
        default=None,
        description="Human-readable reason when available is false",
    )


class Judge0Status(BaseModel):
    """Schema for Judge0 execution status."""

    id: int = Field(..., description="Status ID")
    description: str = Field(..., description="Status description")


class Judge0SubmissionRequest(BaseModel):
    """Schema for Judge0 submission request."""

    language_id: int = Field(..., description="Language ID")
    source_code: str = Field(..., description="Base64 encoded source code")
    stdin: Optional[str] = Field(default="", description="Base64 encoded standard input")
    wait: bool = Field(default=False, description="Wait for execution to complete")


class Judge0SubmissionResponse(BaseModel):
    """Schema for Judge0 submission response."""

    token: str = Field(..., description="Submission token")
    language_id: Optional[int] = Field(default=None, description="Language ID")
    source_code: Optional[str] = Field(default=None, description="Base64 encoded source code")
    stdin: Optional[str] = Field(default=None, description="Base64 encoded standard input")
    stdout: Optional[str] = Field(default=None, description="Base64 encoded standard output")
    stderr: Optional[str] = Field(default=None, description="Base64 encoded standard error")
    compile_output: Optional[str] = Field(default=None, description="Base64 encoded compilation output")
    message: Optional[str] = Field(default=None, description="Base64 encoded message")
    status_id: Optional[int] = Field(default=None, description="Status ID")
    status_description: Optional[str] = Field(default=None, description="Status description")
    created_at: Optional[str] = Field(default=None, description="Creation timestamp")
    finished_at: Optional[str] = Field(default=None, description="Completion timestamp")
    time: Optional[float] = Field(default=None, description="Execution time in seconds")
    memory: Optional[int] = Field(default=None, description="Memory usage in bytes")

    model_config = {"extra": "ignore"}

    @model_validator(mode="before")
    @classmethod
    def flatten_nested_status(cls, data: Any) -> Any:
        """Map Judge0's nested status object onto status_id / status_description."""
        if not isinstance(data, dict):
            return data

        status = data.get("status")
        if isinstance(status, dict):
            if data.get("status_id") is None and status.get("id") is not None:
                data["status_id"] = status["id"]
            if data.get("status_description") is None and status.get("description") is not None:
                data["status_description"] = status["description"]

        return data

    @field_validator("time", mode="before")
    @classmethod
    def coerce_time(cls, value: Any) -> Any:
        """Judge0 may return time as a string."""
        if value is None or value == "":
            return None
        if isinstance(value, str):
            return float(value)
        return value


# Judge0 Status IDs
JUDGE0_STATUS_QUEUED = 1
JUDGE0_STATUS_PROCESSING = 2
JUDGE0_STATUS_ACCEPTED = 3
JUDGE0_STATUS_WRONG_ANSWER = 4
JUDGE0_STATUS_TIME_LIMIT_EXCEEDED = 5
JUDGE0_STATUS_COMPILATION_ERROR = 6
JUDGE0_STATUS_RUNTIME_ERROR = 7
JUDGE0_STATUS_INTERNAL_ERROR = 8
JUDGE0_STATUS_EXECUTABLE_COMPILATION_ERROR = 11
JUDGE0_STATUS_OUT_OF_MEMORY = 12

# Terminal statuses (no further changes expected)
TERMINAL_STATUSES = {
    JUDGE0_STATUS_ACCEPTED,
    JUDGE0_STATUS_WRONG_ANSWER,
    JUDGE0_STATUS_TIME_LIMIT_EXCEEDED,
    JUDGE0_STATUS_COMPILATION_ERROR,
    JUDGE0_STATUS_RUNTIME_ERROR,
    JUDGE0_STATUS_INTERNAL_ERROR,
    JUDGE0_STATUS_EXECUTABLE_COMPILATION_ERROR,
    JUDGE0_STATUS_OUT_OF_MEMORY,
}
