"""Route studio/developer execute requests to Judge0 or Enhanced Python."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.logger import logger
from app.runtime.approved_python_packages import (
    RUNTIME_PROFILES,
    RUNTIME_PYTHON_ENHANCED,
    RUNTIME_PYTHON_STANDARD,
    normalize_runtime_id,
)
from app.services.enhanced_python_service import (
    EnhancedPythonService,
    EnhancedRuntimeRejectedError,
    EnhancedRuntimeUnavailableError,
)
from app.services.judge0_service import Judge0Service
from app.services import package_service


PYTHON_LANGUAGE_IDS = {70, 71}


async def dispatch_execute(
    db: Session,
    *,
    language_id: int,
    source_code: str,
    stdin: str = "",
    runtime_id: Optional[str] = None,
    project_id: Optional[int] = None,
    user=None,
) -> dict[str, Any]:
    """
    Backward compatible:
    - omit runtime_id → Judge0 (standard) for all languages
    - runtime_id=python-enhanced → Enhanced executor (Python only)
    """
    rid = normalize_runtime_id(runtime_id)

    if rid == RUNTIME_PYTHON_ENHANCED:
        if language_id not in PYTHON_LANGUAGE_IDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="python-enhanced runtime requires a Python language_id (71)",
            )
        if not settings.enhanced_python_enabled:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Enhanced Python runtime is not enabled",
            )
        if project_id is not None and user is not None:
            package_service.validate_project_for_enhanced_execution(
                db, user=user, project_id=project_id
            )

        service = EnhancedPythonService()
        try:
            result = await service.execute_code(source_code=source_code, stdin=stdin)
            result["runtime_id"] = RUNTIME_PYTHON_ENHANCED
            return result
        except EnhancedRuntimeUnavailableError as exc:
            logger.error("Enhanced runtime unavailable: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except EnhancedRuntimeRejectedError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        finally:
            await service.close()

    if rid not in (RUNTIME_PYTHON_STANDARD, RUNTIME_PYTHON_ENHANCED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown runtime_id: {runtime_id}",
        )

    # Standard path — Judge0 (all languages)
    judge0 = Judge0Service()
    try:
        result = await judge0.execute_code(
            language_id=language_id,
            source_code=source_code,
            stdin=stdin,
        )
        result["runtime_id"] = (
            RUNTIME_PYTHON_STANDARD if language_id in PYTHON_LANGUAGE_IDS else None
        )
        return result
    finally:
        await judge0.close()


def list_runtime_profiles(db: Session) -> dict[str, Any]:
    compat = package_service.get_runtime_compat(db)
    enhanced_on = bool(compat.get("enhanced_execution_enabled")) and settings.enhanced_python_enabled
    items = []
    for key, meta in RUNTIME_PROFILES.items():
        available = True
        if key == RUNTIME_PYTHON_ENHANCED:
            available = enhanced_on
        items.append(
            {
                **meta,
                "available": available,
                "packages": (
                    dict(package_service.enhanced_preinstalled_packages())
                    if key == RUNTIME_PYTHON_ENHANCED
                    else {}
                ),
            }
        )
    return {
        "items": items,
        "default_runtime_id": RUNTIME_PYTHON_STANDARD,
        "enhanced_execution_enabled": enhanced_on,
        "notes": compat.get("notes") or [],
    }
