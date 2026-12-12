"""
Pydantic schemas for health check API responses.
"""
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Schema for health check response."""

    backend_status: str = Field(
        default="healthy",
        description="Backend service status"
    )
    judge0_status: str = Field(
        default="unknown",
        description="Judge0 API status"
    )
    languages_count: int = Field(
        default=0,
        description="Number of supported programming languages"
    )
