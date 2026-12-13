"""Keep execution pins, analysis stubs, and the runtime registry aligned."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.runtime.registry import APPROVED_EXECUTION_PACKAGES, ENHANCED_PYTHON_VERSION

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_REQUIREMENTS = ROOT / "enhanced-python-executor" / "requirements-runtime.txt"
STUBS_REQUIREMENTS = ROOT / "language-server" / "requirements-analysis-stubs.txt"
ANALYSIS_REQUIREMENTS = ROOT / "language-server" / "requirements-analysis.txt"

# pandas-stubs 2.0.3.230814 conflicts with numpy==1.24.4 / pandas==2.0.3.
BLOCKED_STUB_PINS = {"pandas-stubs==2.0.3.230814"}

MANDATORY_PINS = {
    "numpy": "1.24.4",
    "pandas": "2.0.3",
    "scipy": "1.10.1",
    "scikit-learn": "1.3.2",
}


def parse_requirement_pins(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}
    if not path.is_file():
        return pins
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-r "):
            continue
        if "==" not in line:
            continue
        name, version = line.split("==", 1)
        pins[name.strip().lower()] = version.strip()
    return pins


def validate_dependency_alignment() -> dict[str, Any]:
    runtime_pins = parse_requirement_pins(RUNTIME_REQUIREMENTS)
    stub_pins = parse_requirement_pins(STUBS_REQUIREMENTS)
    errors: list[str] = []
    if ENHANCED_PYTHON_VERSION != "3.11.11":
        errors.append(f"ENHANCED_PYTHON_VERSION is {ENHANCED_PYTHON_VERSION}, expected 3.11.11")
    for name, version in MANDATORY_PINS.items():
        if APPROVED_EXECUTION_PACKAGES.get(name) != version:
            errors.append(f"registry {name}={APPROVED_EXECUTION_PACKAGES.get(name)} != {version}")
        if runtime_pins.get(name) != version:
            errors.append(f"requirements-runtime {name}={runtime_pins.get(name)} != {version}")
    for name, version in APPROVED_EXECUTION_PACKAGES.items():
        if runtime_pins.get(name) != version:
            errors.append(
                f"{name}: registry {version} vs requirements-runtime {runtime_pins.get(name)}"
            )
    stub_text = (
        STUBS_REQUIREMENTS.read_text(encoding="utf-8") if STUBS_REQUIREMENTS.is_file() else ""
    )
    for blocked in BLOCKED_STUB_PINS:
        if blocked in stub_text and not _line_commented(stub_text, blocked):
            errors.append(f"blocked incompatible stub still active: {blocked}")
    # Stubs must not re-pin runtime packages to a different version.
    for name, version in stub_pins.items():
        if name in APPROVED_EXECUTION_PACKAGES and APPROVED_EXECUTION_PACKAGES[name] != version:
            errors.append(
                f"stub {name}=={version} would upgrade runtime pin "
                f"{APPROVED_EXECUTION_PACKAGES[name]}"
            )
    return {
        "ok": not errors,
        "errors": errors,
        "python_version": ENHANCED_PYTHON_VERSION,
        "runtime_pins": {k: runtime_pins[k] for k in MANDATORY_PINS if k in runtime_pins},
        "stub_packages": sorted(stub_pins),
    }


def _line_commented(text: str, needle: str) -> bool:
    for line in text.splitlines():
        if needle in line:
            stripped = line.strip()
            if stripped.startswith("#"):
                return True
            return False
    return True


def assert_aligned() -> None:
    result = validate_dependency_alignment()
    if not result["ok"]:
        raise RuntimeError("dependency alignment failed: " + "; ".join(result["errors"]))
