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


def test_ensure_workspace_config_writes_enhanced_python_version(tmp_path: Path):
    cfg = lsp_service.ensure_workspace_config(
        tmp_path,
        python_version=ENHANCED_PYTHON_VERSION,
        runtime_id="python-enhanced",
    )
    assert cfg["pythonVersion"] == "3.11"
    written = json.loads((tmp_path / "pyrightconfig.json").read_text(encoding="utf-8"))
    assert written["pythonVersion"] == "3.11"
    assert written["venv"] == ".analysis-venv"
    assert "executionEnvironments" in written


def test_ensure_workspace_config_preserves_standard_python(tmp_path: Path):
    cfg = lsp_service.ensure_workspace_config(
        tmp_path,
        python_version="3.8.1",
        runtime_id="python-standard",
    )
    assert cfg["pythonVersion"] == "3.8"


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
