"""Compatibility exports — canonical definitions live in app.runtime.registry."""

from __future__ import annotations

from app.runtime.registry import (  # noqa: F401
    APPROVED_EXECUTION_PACKAGES,
    ENHANCED_PYTHON_VERSION,
    RUNTIME_PROFILES,
    RUNTIME_PYTHON_ENHANCED,
    RUNTIME_PYTHON_STANDARD,
    normalize_runtime_id,
)

__all__ = [
    "APPROVED_EXECUTION_PACKAGES",
    "ENHANCED_PYTHON_VERSION",
    "RUNTIME_PROFILES",
    "RUNTIME_PYTHON_ENHANCED",
    "RUNTIME_PYTHON_STANDARD",
    "normalize_runtime_id",
]
