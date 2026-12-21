"""SDK configuration helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

ENV_API_KEY = "BTCCODE_API_KEY"
ENV_BASE_URL = "BTCCODE_BASE_URL"
ENV_TIMEOUT = "BTCCODE_TIMEOUT"
DEFAULT_BASE_URL = "http://127.0.0.1:8000"

# Friendly language aliases -> Judge0 language_id (verified common IDs)
LANGUAGE_ALIASES: dict[str, int] = {
    "python": 71,
    "python3": 71,
    "py": 71,
    "python-enhanced": 71,
    "enhanced-python": 71,
    "javascript": 63,
    "js": 63,
    "node": 63,
    "typescript": 74,
    "ts": 74,
    "java": 62,
    "c": 50,
    "cpp": 54,
    "c++": 54,
    "csharp": 51,
    "c#": 51,
    "cs": 51,
    "go": 60,
    "golang": 60,
    "rust": 73,
    "php": 68,
    "ruby": 72,
    "rb": 72,
}

# Runtime id aliases for Enhanced Python (Judge0 language_id stays 71).
RUNTIME_ALIASES: dict[str, str] = {
    "python-enhanced": "python-enhanced",
    "enhanced-python": "python-enhanced",
    "enhanced": "python-enhanced",
    "python-standard": "python-standard",
    "standard": "python-standard",
    "judge0": "python-standard",
}


@dataclass(frozen=True)
class BTCCodeConfig:
    api_key: str
    base_url: str
    timeout: float = 60.0
    connect_timeout: float = 10.0
    max_retries: int = 2


def normalize_base_url(base_url: Optional[str]) -> str:
    """
    Accept either origin (http://host:8000) or API root (http://host:8000/api/v1).
    Internal request paths always start with /api/v1/...
    """
    raw = (base_url or os.environ.get(ENV_BASE_URL) or DEFAULT_BASE_URL).rstrip("/")
    if raw.endswith("/api/v1"):
        raw = raw[: -len("/api/v1")]
    return raw.rstrip("/")


def resolve_api_key(api_key: Optional[str]) -> str:
    key = api_key or os.environ.get(ENV_API_KEY) or ""
    if not key:
        raise ValueError(f"API key required. Pass api_key=... or set {ENV_API_KEY}.")
    return key


def resolve_timeout(timeout: Optional[float]) -> float:
    if timeout is not None:
        return float(timeout)
    env = os.environ.get(ENV_TIMEOUT)
    if env:
        return float(env)
    return 60.0


def resolve_language_id(language: str | int | None = None, language_id: int | None = None) -> int:
    if language_id is not None:
        return int(language_id)
    if language is None:
        raise ValueError("Provide language= or language_id=")
    if isinstance(language, int):
        return language
    key = str(language).strip().lower()
    if key.isdigit():
        return int(key)
    if key in LANGUAGE_ALIASES:
        return LANGUAGE_ALIASES[key]
    raise ValueError(
        f"Unknown language '{language}'. Pass language_id= explicitly or use a known alias "
        f"({', '.join(sorted(LANGUAGE_ALIASES))})."
    )


def load_config(
    *,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    timeout: Optional[float] = None,
    connect_timeout: float = 10.0,
    max_retries: int = 2,
) -> BTCCodeConfig:
    return BTCCodeConfig(
        api_key=resolve_api_key(api_key),
        base_url=normalize_base_url(base_url),
        timeout=resolve_timeout(timeout),
        connect_timeout=connect_timeout,
        max_retries=max_retries,
    )
