#!/usr/bin/env python3
"""Sanitized IntelliSense environment diagnostic (no source, JWT, or tickets)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.runtime.dependency_sync import validate_dependency_alignment
from app.runtime.environment_manager import environment_health
from app.runtime.registry import get_runtime
from app.services import lsp_service


def main() -> int:
    spec = get_runtime("python-enhanced")
    health = environment_health(spec)
    pins = validate_dependency_alignment()
    payload = {
        "pyright_available": lsp_service._pyright_available(),
        "runtime_id": spec.id,
        "python_version": spec.python_version,
        "analysis": health.as_dict(),
        "dependency_alignment": {
            "ok": pins["ok"],
            "errors": pins["errors"],
            "runtime_pins": pins["runtime_pins"],
        },
    }
    print(json.dumps(payload, indent=2))
    return 0 if pins["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
