"""Structured exceptions for the btcCode Python SDK."""

from __future__ import annotations

from typing import Any, Optional


class BTCCodeError(Exception):
    """Base SDK error."""

    def __init__(self, message: str, *, status_code: Optional[int] = None, payload: Any = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.payload = payload


class AuthenticationError(BTCCodeError):
    """Invalid, missing, revoked, or expired API key / credentials."""


class UnauthorizedError(AuthenticationError):
    """HTTP 401."""


class ExpiredKeyError(UnauthorizedError):
    """API key has expired."""


class RevokedKeyError(UnauthorizedError):
    """API key has been revoked."""


class ForbiddenError(BTCCodeError):
    """HTTP 403 — permission / tenant isolation."""


class UnsupportedOperationError(BTCCodeError):
    """Operation not supported by the current API contract."""


class ValidationError(BTCCodeError):
    """HTTP 400 / 422 request validation failures."""


class NotFoundError(BTCCodeError):
    """HTTP 404."""


class RateLimitError(BTCCodeError):
    """HTTP 429 rate limit."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 429,
        payload: Any = None,
        retry_after: Optional[float] = None,
    ):
        super().__init__(message, status_code=status_code, payload=payload)
        self.retry_after = retry_after


class QuotaExhaustedError(RateLimitError):
    """Daily/monthly quota exhausted (also HTTP 429)."""


class PackageInstallError(BTCCodeError):
    """Package install job failed or was blocked."""


class TimeoutError(BTCCodeError):
    """Request or wait_for_submission timed out."""


class CompilerUnavailableError(BTCCodeError):
    """Judge0 / compiler backend unavailable (503)."""


class LanguageServerUnavailableError(BTCCodeError):
    """Pyright / IntelliSense unavailable (503/502/504)."""


class UnexpectedResponseError(BTCCodeError):
    """Response could not be parsed or had an unexpected shape."""


def raise_for_status(status_code: int, payload: Any, headers: Optional[dict] = None) -> None:
    headers = headers or {}
    detail = _detail(payload) or f"HTTP {status_code}"
    retry_after = _retry_after(headers)

    if status_code in (401,):
        lowered = detail.lower()
        if "expired" in lowered:
            raise ExpiredKeyError(detail, status_code=status_code, payload=payload)
        if "revoked" in lowered:
            raise RevokedKeyError(detail, status_code=status_code, payload=payload)
        raise UnauthorizedError(detail, status_code=status_code, payload=payload)
    if status_code == 403:
        raise ForbiddenError(detail, status_code=status_code, payload=payload)
    if status_code in (400, 422):
        raise ValidationError(detail, status_code=status_code, payload=payload)
    if status_code == 404:
        raise NotFoundError(detail, status_code=status_code, payload=payload)
    if status_code == 429:
        lowered = detail.lower()
        cls = QuotaExhaustedError if "quota" in lowered else RateLimitError
        raise cls(detail, status_code=status_code, payload=payload, retry_after=retry_after)
    if status_code in (502, 504) and "language" in detail.lower():
        raise LanguageServerUnavailableError(detail, status_code=status_code, payload=payload)
    if status_code == 503:
        if "language" in detail.lower() or "pyright" in detail.lower():
            raise LanguageServerUnavailableError(detail, status_code=status_code, payload=payload)
        raise CompilerUnavailableError(detail, status_code=status_code, payload=payload)
    if status_code >= 400:
        raise BTCCodeError(detail, status_code=status_code, payload=payload)


def _detail(payload: Any) -> str:
    if payload is None:
        return ""
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        d = payload.get("detail", payload)
        if isinstance(d, str):
            return d
        return str(d)
    return str(payload)


def _retry_after(headers: dict) -> Optional[float]:
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None
