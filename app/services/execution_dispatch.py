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
from app.runtime.language_catalog import PYTHON_LANGUAGE_IDS, fallback_languages
from app.schemas.judge0 import Judge0Language
from app.services.enhanced_python_service import (
    EnhancedPythonService,
    EnhancedRuntimeRejectedError,
    EnhancedRuntimeUnavailableError,
)
from app.services.judge0_service import Judge0Service
from app.services import package_service


async def probe_judge0() -> bool:
    service = Judge0Service()
    try:
        return await service.check_health()
    except Exception:  # noqa: BLE001
        return False
    finally:
        await service.close()


async def probe_enhanced() -> bool:
    if not settings.enhanced_python_enabled:
        return False
    service = EnhancedPythonService()
    try:
        await service.health()
        return True
    except Exception:  # noqa: BLE001
        return False
    finally:
        await service.close()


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
    - runtime_id=python-enhanced → Enhanced executor (Python only); never calls Judge0
    """
    rid = normalize_runtime_id(runtime_id)

    if rid == RUNTIME_PYTHON_ENHANCED:
        if language_id not in PYTHON_LANGUAGE_IDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="python-enhanced runtime requires a Python language_id (70 or 71)",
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

    # Standard path — Judge0 (all languages). Enhanced is never consulted here.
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


async def list_runtime_profiles(db: Session) -> dict[str, Any]:
    """Runtime discovery with live health probes (not config-only flags)."""
    compat = package_service.get_runtime_compat(db)
    enhanced_configured = bool(compat.get("enhanced_execution_enabled")) and (
        settings.enhanced_python_enabled
    )

    judge0_ok = await probe_judge0()
    enhanced_ok = await probe_enhanced() if enhanced_configured else False

    notes = list(compat.get("notes") or [])
    service_bits: list[str] = []
    if not judge0_ok:
        service_bits.append(
            "Judge0 (Python Standard / multi-language) is currently unavailable."
        )
    if enhanced_configured and not enhanced_ok:
        service_bits.append("Python Enhanced executor is configured but not reachable.")
    if enhanced_ok and not judge0_ok:
        service_bits.append(
            "Python Enhanced remains available — select it in Code Studio to run NumPy/Pandas/etc."
        )
    service_message = " ".join(service_bits) if service_bits else None

    items = []
    for key, meta in RUNTIME_PROFILES.items():
        if key == RUNTIME_PYTHON_STANDARD:
            available = judge0_ok
            reason = None if available else "Judge0 service unavailable"
        elif key == RUNTIME_PYTHON_ENHANCED:
            if not enhanced_configured:
                available = False
                reason = "Enhanced Python runtime is not enabled"
            elif not enhanced_ok:
                available = False
                reason = "Enhanced Python executor is unreachable"
            else:
                available = True
                reason = None
        else:
            available = False
            reason = "Unknown runtime"

        items.append(
            {
                **meta,
                "available": available,
                "unavailable_reason": reason,
                "packages": (
                    dict(package_service.enhanced_preinstalled_packages())
                    if key == RUNTIME_PYTHON_ENHANCED
                    else {}
                ),
            }
        )

    default_id = RUNTIME_PYTHON_STANDARD
    if not judge0_ok and enhanced_ok:
        default_id = RUNTIME_PYTHON_ENHANCED

    return {
        "items": items,
        "default_runtime_id": default_id,
        "enhanced_execution_enabled": enhanced_configured,
        "judge0_available": judge0_ok,
        "enhanced_available": enhanced_ok,
        "notes": notes,
        "service_message": service_message,
    }


async def list_languages_for_studio() -> list[Judge0Language]:
    """
    Languages catalog for Code Studio.

    Never hard-fails with 503 when Judge0 is down — returns a degraded catalog
    so Enhanced Python can still be selected.
    """
    judge0 = Judge0Service()
    languages: list[Judge0Language] = []
    judge0_ok = False
    try:
        languages = await judge0.get_languages()
        judge0_ok = True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Judge0 languages unavailable — using fallback catalog: %s", exc)
        languages = fallback_languages()
    finally:
        await judge0.close()

    enhanced_ok = False
    if settings.enhanced_python_enabled:
        enhanced_ok = await probe_enhanced()

    reason = "Judge0 service unavailable — use Python Enhanced for Python execution"
    result: list[Judge0Language] = []
    for lang in languages:
        lang_id = lang.id
        name = lang.name
        if judge0_ok:
            result.append(
                Judge0Language(id=lang_id, name=name, available=True, unavailable_reason=None)
            )
            continue

        # Judge0 down: only Python stays selectable when Enhanced is healthy.
        if lang_id in PYTHON_LANGUAGE_IDS and enhanced_ok:
            result.append(
                Judge0Language(
                    id=lang_id,
                    name=name,
                    available=True,
                    unavailable_reason=None,
                )
            )
        else:
            result.append(
                Judge0Language(
                    id=lang_id,
                    name=name,
                    available=False,
                    unavailable_reason=reason,
                )
            )
    return result
