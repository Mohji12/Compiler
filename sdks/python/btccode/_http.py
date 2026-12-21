"""Shared HTTP helpers for sync/async clients."""

from __future__ import annotations

import time
from typing import Any, Mapping, MutableMapping, Optional

import httpx

from btccode.config import normalize_base_url, resolve_api_key
from btccode.errors import TimeoutError as SDKTimeoutError
from btccode.errors import UnexpectedResponseError, raise_for_status

# Safe to retry (read-only / idempotent)
_RETRYABLE_METHODS = frozenset({"GET", "HEAD"})


def resolve_base_url(base_url: Optional[str]) -> str:
    return normalize_base_url(base_url)


def auth_headers(api_key: str) -> dict[str, str]:
    return {
        "X-API-Key": api_key,
        "Accept": "application/json",
    }


def should_retry(method: str, status_code: Optional[int], exc: Optional[BaseException]) -> bool:
    if method.upper() not in _RETRYABLE_METHODS:
        return False
    if isinstance(exc, (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError)):
        return True
    if status_code in {408, 425, 429, 500, 502, 503, 504}:
        return True
    return False


def parse_json(response: httpx.Response) -> Any:
    if response.status_code == 204 or not response.content:
        return None
    try:
        return response.json()
    except Exception as exc:
        raise UnexpectedResponseError(
            f"Invalid JSON response ({response.status_code})",
            status_code=response.status_code,
            payload=response.text[:500],
        ) from exc


def handle_response(response: httpx.Response) -> Any:
    payload = parse_json(response)
    if response.status_code >= 400:
        raise_for_status(response.status_code, payload, dict(response.headers))
    return payload


def retry_after_seconds(headers: Mapping[str, str], attempt: int) -> float:
    """Exponential backoff with jitter; honor Retry-After when present."""
    import random

    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is not None:
        try:
            return max(float(raw), 0.1)
        except (TypeError, ValueError):
            pass
    base = min(2 ** attempt, 8.0)
    jitter = random.uniform(0.0, min(0.5, base * 0.25))
    return base + jitter


def sleep_backoff(seconds: float) -> None:
    time.sleep(seconds)


async def asleep_backoff(seconds: float) -> None:
    import asyncio

    await asyncio.sleep(seconds)


class RequestConfig:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        timeout: float = 60.0,
        connect_timeout: float = 10.0,
        max_retries: int = 2,
    ) -> None:
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self.connect_timeout = connect_timeout
        self.max_retries = max_retries

    def httpx_timeout(self) -> httpx.Timeout:
        return httpx.Timeout(self.timeout, connect=self.connect_timeout)

    def url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return f"{self.base_url}{path}"

    def headers(self, extra: Optional[MutableMapping[str, str]] = None) -> dict[str, str]:
        headers = auth_headers(self.api_key)
        if extra:
            headers.update(extra)
        return headers


def map_timeout(exc: BaseException) -> None:
    if isinstance(exc, httpx.TimeoutException):
        raise SDKTimeoutError(str(exc) or "Request timed out") from exc
