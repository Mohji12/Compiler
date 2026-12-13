"""Phases 3–6 — environment manager, config engine, package discovery."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.runtime.dependency_sync import assert_aligned, validate_dependency_alignment
from app.runtime.environment_manager import (
    assert_no_client_interpreter,
    build_pyright_config,
    package_status,
    pyright_process_env,
    resolve_runtime,
    write_pyright_config,
)
from app.runtime.registry import ANALYSIS_SITE_PACKAGES_POSIX, RUNTIME_PYTHON_ENHANCED


def test_resolve_runtime_aliases_and_versions():
    assert resolve_runtime(runtime_id="python-with-libs").id == RUNTIME_PYTHON_ENHANCED
    assert resolve_runtime(python_version="3.11.11").id == RUNTIME_PYTHON_ENHANCED
    assert resolve_runtime(python_version="3.8.1").id == "python-standard"


def test_pyright_config_always_includes_canonical_analysis_path(tmp_path: Path):
    cfg, meta = build_pyright_config(
        tmp_path, runtime_id="python-enhanced", python_version="3.11.11"
    )
    assert ANALYSIS_SITE_PACKAGES_POSIX in (cfg.get("extraPaths") or [])
    assert "venv" not in cfg
    assert meta["runtime_id"] == "python-enhanced"
    written = write_pyright_config(tmp_path, runtime_id="python-enhanced")
    disk = (tmp_path / "pyrightconfig.json").read_text(encoding="utf-8")
    assert ANALYSIS_SITE_PACKAGES_POSIX in disk
    assert written["pythonVersion"] == "3.11"


def test_standard_runtime_omits_third_party_extra_paths(tmp_path: Path):
    cfg, _meta = build_pyright_config(tmp_path, runtime_id="python-standard")
    extra = cfg.get("extraPaths") or []
    assert ANALYSIS_SITE_PACKAGES_POSIX not in extra


def test_pyright_env_does_not_hijack_workspace(monkeypatch):
    monkeypatch.setenv("PATH", "/opt/venv/bin:/usr/bin")
    monkeypatch.setenv("VIRTUAL_ENV", "/opt/analysis-runtime")
    env = pyright_process_env()
    assert not env["PATH"].startswith("/opt/analysis-runtime")
    assert "VIRTUAL_ENV" not in env


def test_client_interpreter_rejected():
    with pytest.raises(ValueError):
        assert_no_client_interpreter("/home/user/custom/python")
    assert_no_client_interpreter(None)
    assert_no_client_interpreter("/opt/analysis-runtime/bin/python")


def test_baked_packages_are_analysis_ready_without_lock():
    st = package_status("numpy", "1.24.4", catalogue_available=True, locked=False)
    assert st.runtime_preinstalled is True
    assert st.analysis_available is True
    assert st.execution_available is True
    other = package_status("numpy", "9.9.9", catalogue_available=True, locked=True)
    assert other.runtime_preinstalled is False
    assert other.execution_available is False


def test_dependency_manifests_aligned():
    result = validate_dependency_alignment()
    assert result["ok"], result["errors"]
    assert_aligned()
    assert result["python_version"] == "3.11.11"
    assert result["runtime_pins"]["numpy"] == "1.24.4"
    assert result["runtime_pins"]["pandas"] == "2.0.3"
    assert result["runtime_pins"]["scipy"] == "1.10.1"
    assert result["runtime_pins"]["scikit-learn"] == "1.3.2"
