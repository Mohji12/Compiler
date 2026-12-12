"""Enhanced Python executor HTTP API (internal compiler network only)."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.runner import run_python

APP = FastAPI(
    title="btcCode Enhanced Python Executor",
    version="0.1.0",
    docs_url=None,
    redoc_url=None,
)

PACKAGES_FILE = Path(os.environ.get("PACKAGES_MANIFEST", "/opt/runtime/packages.txt"))


def _load_packages() -> dict[str, str]:
    out: dict[str, str] = {}
    if not PACKAGES_FILE.exists():
        return out
    for line in PACKAGES_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "==" not in line:
            continue
        name, ver = line.split("==", 1)
        out[name.strip().lower()] = ver.strip()
    return out


class ExecuteBody(BaseModel):
    source_code: str = Field(..., min_length=1, max_length=200000)
    stdin: str = Field(default="", max_length=50000)


@APP.get("/health")
def health():
    py = Path(os.environ.get("RUNTIME_PYTHON", "/opt/runtime/bin/python"))
    return {
        "status": "ok" if py.exists() else "degraded",
        "runtime_id": "python-enhanced",
        "python": os.environ.get("ENHANCED_PYTHON_VERSION", "3.11"),
    }


@APP.get("/runtime")
def runtime_info():
    packages = _load_packages()
    return {
        "runtime_id": "python-enhanced",
        "python_version": os.environ.get("ENHANCED_PYTHON_VERSION", "3.11.11"),
        "packages": packages,
        "limits": {
            "wall_time_seconds": float(os.environ.get("WALL_TIME_LIMIT", "15")),
            "cpu_time_seconds": int(os.environ.get("CPU_TIME_LIMIT", "5")),
            "memory_bytes": int(os.environ.get("MEMORY_LIMIT_BYTES", str(512 * 1024 * 1024))),
            "max_processes": int(os.environ.get("MAX_PROCESSES", "32")),
            "max_output_bytes": int(os.environ.get("MAX_OUTPUT_BYTES", "65536")),
        },
        "isolation": {
            "network_namespace": os.environ.get("USE_UNSHARE_NET", "1"),
            "read_only_dependencies": True,
            "trusted_local_only": True,
            "public_untrusted_approved": False,
        },
    }


@APP.post("/execute")
def execute(body: ExecuteBody):
    if not Path(os.environ.get("RUNTIME_PYTHON", "/opt/runtime/bin/python")).exists():
        raise HTTPException(status_code=503, detail="Enhanced runtime Python missing")
    return run_python(body.source_code, body.stdin or "")
