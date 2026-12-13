"""Phase 15.16 — Pyright analysis config / shared deps unit tests."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.runtime.approved_python_packages import ENHANCED_PYTHON_VERSION
from app.services import lsp_service
from scripts.seed_package_catalogue import main as seed_catalogue

client = TestClient(app)


def setup_module():
    seed_catalogue()


def _auth():
    email = f"lspcfg_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_major_minor_and_resolve_versions():
    assert lsp_service.major_minor_python_version("3.11.11") == "3.11"
    assert lsp_service.major_minor_python_version("3.8.1") == "3.8"
    assert (
        lsp_service.resolve_analysis_python_version(runtime_id="python-enhanced")
        == ENHANCED_PYTHON_VERSION
    )
    assert (
        lsp_service.resolve_analysis_python_version(runtime_id="python-standard")
        == "3.8.1"
    )


def test_ensure_workspace_config_writes_enhanced_python_version(
    tmp_path: Path, monkeypatch
):
    shared = tmp_path / "shared-site-packages"
    shared.mkdir()
    monkeypatch.setenv("ANALYSIS_SITE_PACKAGES", str(shared))
    workspace = tmp_path / "ws"
    workspace.mkdir()
    cfg = lsp_service.ensure_workspace_config(
        workspace,
        python_version=ENHANCED_PYTHON_VERSION,
        runtime_id="python-enhanced",
    )
    assert cfg["pythonVersion"] == "3.11"
    written = json.loads((workspace / "pyrightconfig.json").read_text(encoding="utf-8"))
    assert written["pythonVersion"] == "3.11"
    # venv keys intentionally omitted — they stall pyright-langserver completion.
    assert "venv" not in written
    assert "venvPath" not in written
    assert "executionEnvironments" in written
    assert str(shared.resolve()) in written["extraPaths"]
    assert str(shared.resolve()) in written["executionEnvironments"][0]["extraPaths"]


def test_ensure_workspace_config_preserves_standard_python(tmp_path: Path):
    cfg = lsp_service.ensure_workspace_config(
        tmp_path,
        python_version="3.8.1",
        runtime_id="python-standard",
    )
    assert cfg["pythonVersion"] == "3.8"


def test_top_level_extra_paths_survive_repeated_rewrites(tmp_path: Path, monkeypatch):
    """Backend restart / new LSP session must not drop global extraPaths."""
    shared = tmp_path / "analysis-runtime" / "lib" / "python3.11" / "site-packages"
    shared.mkdir(parents=True)
    monkeypatch.setenv("ANALYSIS_SITE_PACKAGES", str(shared))
    workspace = tmp_path / "project_ws"
    workspace.mkdir()

    first = lsp_service.ensure_workspace_config(
        workspace,
        python_version="3.11.11",
        runtime_id="python-enhanced",
    )
    assert str(shared.resolve()) in first.get("extraPaths", [])

    # Simulate operator manual edit + subsequent backend rewrite (ticket / session).
    manual = json.loads((workspace / "pyrightconfig.json").read_text(encoding="utf-8"))
    manual["extraPaths"] = ["/tmp/should-be-replaced"]
    (workspace / "pyrightconfig.json").write_text(json.dumps(manual), encoding="utf-8")

    for _ in range(3):
        rewritten = lsp_service.ensure_workspace_config(
            workspace,
            python_version="3.11.11",
            runtime_id="python-enhanced",
        )
        assert str(shared.resolve()) in rewritten["extraPaths"]
        disk = json.loads((workspace / "pyrightconfig.json").read_text(encoding="utf-8"))
        assert str(shared.resolve()) in disk["extraPaths"]
        assert "extraPaths" in disk["executionEnvironments"][0]
        assert str(shared.resolve()) in disk["executionEnvironments"][0]["extraPaths"]


def test_project_overlay_extra_paths_merged_into_execution_env(
    tmp_path: Path, monkeypatch
):
    shared = tmp_path / "shared-site"
    shared.mkdir()
    monkeypatch.setenv("ANALYSIS_SITE_PACKAGES", str(shared))
    workspace = tmp_path / "ws"
    overlay = workspace / ".analysis-venv" / "lib" / "python3.11" / "site-packages"
    overlay.mkdir(parents=True)
    (overlay / "overlaypkg").mkdir()
    (overlay / "overlaypkg" / "__init__.py").write_text("", encoding="utf-8")

    cfg = lsp_service.ensure_workspace_config(
        workspace,
        python_version="3.11.11",
        runtime_id="python-enhanced",
    )
    assert str(shared.resolve()) in cfg["extraPaths"]
    env_paths = cfg["executionEnvironments"][0]["extraPaths"]
    assert str(shared.resolve()) in env_paths
    assert str(overlay.resolve()) in env_paths


def test_rejects_non_server_controlled_analysis_paths(tmp_path: Path, monkeypatch):
    evil = tmp_path / "evil-packages"
    evil.mkdir()
    monkeypatch.delenv("ANALYSIS_SITE_PACKAGES", raising=False)
    monkeypatch.setattr(
        lsp_service,
        "DEFAULT_SHARED_SITE_PACKAGES",
        tmp_path / "missing-default",
    )
    assert lsp_service.shared_site_package_paths() == []
    assert lsp_service._is_server_controlled_analysis_path(evil) is False
    # Rewrites never copy arbitrary paths out of a previously edited config.
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "pyrightconfig.json").write_text(
        json.dumps({"extraPaths": [str(evil)]}),
        encoding="utf-8",
    )
    cfg = lsp_service.ensure_workspace_config(
        workspace,
        python_version="3.11.11",
        runtime_id="python-enhanced",
    )
    assert "extraPaths" not in cfg or str(evil.resolve()) not in cfg.get("extraPaths", [])


def test_ticket_rewrites_pyrightconfig_for_project():
    headers = _auth()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Analysis Config", "python_version": "3.11.11"},
    ).json()
    assert project["python_version"] == "3.11.11"

    ticket = client.post(
        "/api/v1/lsp/ticket",
        headers=headers,
        json={"project_id": project["id"]},
    )
    assert ticket.status_code == 200
    body = ticket.json()
    assert body["python_version"] == "3.11"

    workspace = lsp_service.workspace_for(
        # owner id is not in response; derive from workspace path via ticket side-effect
        # by scanning the fresh project folder under DATA_ROOT
        _owner_id_from_project(headers, project["id"]),
        project["id"],
    )
    cfg = json.loads((workspace / "pyrightconfig.json").read_text(encoding="utf-8"))
    assert cfg["pythonVersion"] == "3.11"
    # When shared analysis root exists in the environment, top-level extraPaths
    # must be present after ticket issuance (same rewrite path as session start).
    shared = lsp_service.shared_site_package_paths()
    if shared:
        assert cfg.get("extraPaths") == shared
        assert shared[0] in cfg["executionEnvironments"][0].get("extraPaths", [])


def _owner_id_from_project(headers, project_id: int) -> int:
    # /projects/{id} returns owner implicitly via auth; use me endpoint if present
    me = client.get("/api/v1/auth/me", headers=headers)
    if me.status_code == 200 and "id" in me.json():
        return me.json()["id"]
    # Fallback: find newest workspace for this project_id
    root = lsp_service.DATA_ROOT
    for user_dir in root.glob("user_*"):
        candidate = user_dir / f"project_{project_id}"
        if candidate.exists():
            return int(user_dir.name.split("_", 1)[1])
    raise AssertionError("workspace not found")


def test_tenant_isolation_on_ticket():
    a = _auth()
    b = _auth()
    project = client.post(
        "/api/v1/projects",
        headers=a,
        json={"name": "Private analysis"},
    ).json()
    denied = client.post(
        "/api/v1/lsp/ticket",
        headers=b,
        json={"project_id": project["id"]},
    )
    assert denied.status_code == 403


def test_lsp_status_reports_shared_analysis_fields():
    headers = _auth()
    response = client.get("/api/v1/lsp/status", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "shared_analysis" in data
    assert data["enhanced_python_version"] == ENHANCED_PYTHON_VERSION
    assert data["standard_python_version"] == "3.8.1"


def test_extra_paths_follow_project_runtime_not_default(tmp_path: Path):
    enhanced = tmp_path / "enhanced"
    standard = tmp_path / "standard"
    enhanced.mkdir()
    standard.mkdir()
    lsp_service.ensure_workspace_config(
        enhanced, python_version="3.11.11", runtime_id="python-enhanced"
    )
    lsp_service.ensure_workspace_config(
        standard, python_version="3.8.1", runtime_id="python-standard"
    )
    enhanced_paths = lsp_service.extra_paths_for_workspace(enhanced)
    standard_paths = lsp_service.extra_paths_for_workspace(standard)
    cfg_e = json.loads((enhanced / "pyrightconfig.json").read_text(encoding="utf-8"))
    cfg_s = json.loads((standard / "pyrightconfig.json").read_text(encoding="utf-8"))
    assert enhanced_paths == (
        (cfg_e.get("executionEnvironments") or [{}])[0].get("extraPaths") or []
    )
    assert standard_paths == (
        (cfg_s.get("executionEnvironments") or [{}])[0].get("extraPaths") or []
    )
    meta = json.loads((enhanced / ".analysis-meta.json").read_text(encoding="utf-8"))
    assert meta.get("runtime_id") in {"python-enhanced", "python-with-libs"}


def test_configuration_item_keeps_extra_paths():
    extra = ["/opt/analysis-runtime/lib/python3.11/site-packages"]
    py = "/opt/analysis-runtime/bin/python"
    assert (
        lsp_service.configuration_item_result(
            {"section": "python.analysis.extraPaths"},
            extra_paths=extra,
            python_path=py,
        )
        == extra
    )
    python_section = lsp_service.configuration_item_result(
        {"section": "python"},
        extra_paths=extra,
        python_path=py,
    )
    assert "pythonPath" not in python_section
    assert python_section["analysis"]["extraPaths"] == extra
    assert (
        lsp_service.configuration_item_result(
            {"section": "python.pythonPath"},
            extra_paths=extra,
            python_path=py,
        )
        is None
    )
    analysis = lsp_service.configuration_item_result(
        {"section": "python.analysis"},
        extra_paths=extra,
        python_path=py,
    )
    assert analysis["extraPaths"] == extra
    assert analysis["autoSearchPaths"] is False
    assert python_section["analysis"]["autoSearchPaths"] is False
