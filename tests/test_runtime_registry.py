"""Phase 2 — centralized runtime registry is the single source of truth."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.runtime.registry import (
    APPROVED_EXECUTION_PACKAGES,
    ENHANCED_PYTHON_VERSION,
    RUNTIME_PYTHON_ENHANCED,
    RUNTIME_PYTHON_STANDARD,
    get_runtime,
    normalize_runtime_id,
    runtime_for_python_version,
)

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_REQUIREMENTS = ROOT / "enhanced-python-executor" / "requirements-runtime.txt"


def _pins_from_requirements(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-r "):
            continue
        if "==" not in line:
            continue
        name, version = line.split("==", 1)
        pins[name.strip().lower()] = version.strip()
    return pins


def test_aliases_collapse_to_two_canonical_ids():
    assert normalize_runtime_id(None) == RUNTIME_PYTHON_STANDARD
    assert normalize_runtime_id("python-with-libs") == RUNTIME_PYTHON_ENHANCED
    assert normalize_runtime_id("judge0-python-3.8.1-standard") == RUNTIME_PYTHON_STANDARD
    assert normalize_runtime_id("enhanced") == RUNTIME_PYTHON_ENHANCED
    assert get_runtime("python-with-libs").id == RUNTIME_PYTHON_ENHANCED
    with pytest.raises(KeyError):
        get_runtime("not-a-runtime")


def test_enhanced_pins_match_executor_manifest_and_mandatory_versions():
    pins = _pins_from_requirements(RUNTIME_REQUIREMENTS)
    for name, version in APPROVED_EXECUTION_PACKAGES.items():
        assert pins[name] == version, f"{name} registry {version} != requirements {pins.get(name)}"
    assert ENHANCED_PYTHON_VERSION == "3.11.11"
    spec = get_runtime(RUNTIME_PYTHON_ENHANCED)
    assert spec.packages["numpy"] == "1.24.4"
    assert spec.packages["pandas"] == "2.0.3"
    assert spec.packages["scipy"] == "1.10.1"
    assert spec.packages["scikit-learn"] == "1.3.2"
    assert spec.python_version == "3.11.11"


def test_standard_has_no_third_party_packages():
    spec = get_runtime(RUNTIME_PYTHON_STANDARD)
    assert spec.packages == {}
    assert spec.capabilities.supports_packages is False
    assert spec.analysis.extra_paths == ()
    assert spec.execution.kind == "judge0"
    assert spec.execution.language_id == 71


def test_enhanced_analysis_and_execution_paths_are_distinct():
    spec = get_runtime(RUNTIME_PYTHON_ENHANCED)
    assert spec.analysis.executes_user_code is False
    assert spec.analysis.isolated_from_fastapi is True
    assert spec.analysis.site_packages == (
        "/opt/analysis-runtime/lib/python3.11/site-packages"
    )
    assert spec.analysis.extra_paths == (
        "/opt/analysis-runtime/lib/python3.11/site-packages",
    )
    assert spec.execution.python == "/opt/runtime/bin/python"
    assert spec.execution.kind == "enhanced-executor"
    assert spec.execution.public_untrusted_enabled is False
    assert spec.db_slug == "python-with-libs"


def test_python_version_selects_registry_runtime():
    assert runtime_for_python_version("3.8.1").id == RUNTIME_PYTHON_STANDARD
    assert runtime_for_python_version("3.11.11").id == RUNTIME_PYTHON_ENHANCED
    assert runtime_for_python_version(None).id == RUNTIME_PYTHON_ENHANCED


def test_api_profile_exposes_analysis_fields():
    profile = get_runtime(RUNTIME_PYTHON_ENHANCED).to_api_profile()
    assert profile["id"] == "python-enhanced"
    assert "/opt/analysis-runtime" in profile["analysis_site_packages"]
    assert profile["packages"]["numpy"] == "1.24.4"
