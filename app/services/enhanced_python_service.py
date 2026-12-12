"""Client for the isolated Enhanced Python executor service."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from app.config import settings
from app.logger import logger
from app.runtime.approved_python_packages import (
    APPROVED_EXECUTION_PACKAGES,
    RUNTIME_PYTHON_ENHANCED,
)


class EnhancedRuntimeUnavailableError(Exception):
    pass


class EnhancedRuntimeRejectedError(Exception):
    pass


class EnhancedPythonService:
    def __init__(self, base_url: Optional[str] = None, timeout: float = 30.0):
        self.base_url = (base_url or settings.enhanced_python_url).rstrip("/")
        self._client = httpx.AsyncClient(timeout=timeout)

    async def close(self) -> None:
        await self._client.aclose()

    async def health(self) -> dict[str, Any]:
        try:
            resp = await self._client.get(f"{self.base_url}/health")
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:  # noqa: BLE001
            raise EnhancedRuntimeUnavailableError(str(exc)) from exc

    async def runtime_info(self) -> dict[str, Any]:
        try:
            resp = await self._client.get(f"{self.base_url}/runtime")
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:  # noqa: BLE001
            raise EnhancedRuntimeUnavailableError(str(exc)) from exc

    async def execute_code(self, *, source_code: str, stdin: str = "") -> dict[str, Any]:
        if not settings.enhanced_python_enabled:
            raise EnhancedRuntimeUnavailableError(
                "Enhanced Python runtime is disabled by configuration"
            )
        try:
            resp = await self._client.post(
                f"{self.base_url}/execute",
                json={"source_code": source_code, "stdin": stdin or ""},
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Enhanced Python executor connection failed: %s", exc)
            raise EnhancedRuntimeUnavailableError(
                "Failed to connect to Enhanced Python executor"
            ) from exc

        if resp.status_code >= 500:
            raise EnhancedRuntimeUnavailableError(
                f"Enhanced Python executor error: HTTP {resp.status_code}"
            )
        if resp.status_code >= 400:
            detail = resp.text
            try:
                detail = resp.json().get("detail", detail)
            except Exception:  # noqa: BLE001
                pass
            raise EnhancedRuntimeRejectedError(str(detail))

        data = resp.json()
        data.setdefault("runtime_id", RUNTIME_PYTHON_ENHANCED)
        return data


def package_execution_available(name: str, version: str) -> bool:
    pinned = APPROVED_EXECUTION_PACKAGES.get(name.lower().replace("_", "-"))
    # normalize scikit-learn vs sklearn naming
    if pinned is None:
        aliases = {"sklearn": "scikit-learn", "pillow": "pillow", "pil": "pillow"}
        key = aliases.get(name.lower(), name.lower())
        pinned = APPROVED_EXECUTION_PACKAGES.get(key)
    return pinned is not None and pinned == version
