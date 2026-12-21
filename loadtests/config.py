"""Environment-driven load test configuration.

Never hardcode production credentials. Use dedicated staging keys.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    return float(raw) if raw not in (None, "") else default


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    return int(raw) if raw not in (None, "") else default


def _bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class LoadTestConfig:
    base_url: str
    api_key: str
    jwt_token: str
    users: int
    spawn_rate: float
    run_time: str
    max_submissions: int
    enable_execute: bool
    enable_enhanced: bool
    enable_multilang: bool
    enable_intellisense: bool
    # Abort thresholds (load-generator observed)
    abort_error_rate: float
    abort_p95_ms: float
    abort_cpu_percent: float
    abort_mem_percent: float
    wait_min: float
    wait_max: float


def load_config() -> LoadTestConfig:
    return LoadTestConfig(
        base_url=os.environ.get("BTCCODE_BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
        api_key=os.environ.get("BTCCODE_API_KEY", ""),
        jwt_token=os.environ.get("BTCCODE_JWT", ""),
        users=_int("LOCUST_USERS", 1),
        spawn_rate=_float("LOCUST_SPAWN_RATE", 1.0),
        run_time=os.environ.get("LOCUST_RUN_TIME", "1m"),
        max_submissions=_int("LOCUST_MAX_SUBMISSIONS", 20),
        enable_execute=_bool("LOCUST_ENABLE_EXECUTE", True),
        enable_enhanced=_bool("LOCUST_ENABLE_ENHANCED", False),
        enable_multilang=_bool("LOCUST_ENABLE_MULTILANG", False),
        enable_intellisense=_bool("LOCUST_ENABLE_INTELLISENSE", False),
        abort_error_rate=_float("LOCUST_ABORT_ERROR_RATE", 0.05),
        abort_p95_ms=_float("LOCUST_ABORT_P95_MS", 5000.0),
        abort_cpu_percent=_float("LOCUST_ABORT_CPU_PERCENT", 92.0),
        abort_mem_percent=_float("LOCUST_ABORT_MEM_PERCENT", 92.0),
        wait_min=_float("LOCUST_WAIT_MIN", 1.0),
        wait_max=_float("LOCUST_WAIT_MAX", 3.0),
    )


# Progressive stages — higher stages require explicit LOCUST_APPROVE_STAGE=N
PROGRESSIVE_STAGES = (
    {"users": 1, "spawn_rate": 1, "run_time": "30s", "label": "stage-1"},
    {"users": 5, "spawn_rate": 1, "run_time": "1m", "label": "stage-5"},
    {"users": 10, "spawn_rate": 1, "run_time": "2m", "label": "stage-10"},
    {"users": 25, "spawn_rate": 2, "run_time": "2m", "label": "stage-25"},
    {"users": 50, "spawn_rate": 2, "run_time": "3m", "label": "stage-50"},
    {"users": 100, "spawn_rate": 5, "run_time": "3m", "label": "stage-100"},
)
