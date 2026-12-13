"""Phase 15.17 — Package Manager verification tests."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.runtime.registry import (
    APPROVED_EXECUTION_PACKAGES,
    import_name_for_distribution,
    normalize_distribution_name,
)
from scripts.seed_package_catalogue import main as seed_catalogue

client = TestClient(app)


def setup_module():
    seed_catalogue()


def _auth():
    email = f"pm1517_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_distribution_import_aliases():
    assert normalize_distribution_name("sklearn") == "scikit-learn"
    assert normalize_distribution_name("PIL") == "pillow"
    assert import_name_for_distribution("scikit-learn") == "sklearn"
    assert APPROVED_EXECUTION_PACKAGES["numpy"] == "1.24.4"
    assert APPROVED_EXECUTION_PACKAGES["pandas"] == "2.0.3"
    assert APPROVED_EXECUTION_PACKAGES["scikit-learn"] == "1.3.2"


def test_preinstalled_discovery_on_runtime_endpoint():
    headers = _auth()
    response = client.get("/api/v1/packages/runtime", headers=headers)
    assert response.status_code == 200
    data = response.json()
    names = {p["name"] for p in data["preinstalled_packages"]}
    assert {"numpy", "pandas", "scikit-learn", "scipy"} <= names
    sk = next(p for p in data["preinstalled_packages"] if p["name"] == "scikit-learn")
    assert sk["import_name"] == "sklearn"
    assert sk["version"] == "1.3.2"
    assert sk["runtime_preinstalled"] is True
    assert "analysis_environment" in data


def test_search_by_import_name_sklearn():
    headers = _auth()
    response = client.get("/api/v1/packages/search", headers=headers, params={"q": "sklearn"})
    assert response.status_code == 200
    names = {item["name"] for item in response.json()["items"]}
    assert "scikit-learn" in names
    item = next(i for i in response.json()["items"] if i["name"] == "scikit-learn")
    assert item["import_name"] == "sklearn"
    assert item["runtime_preinstalled"] is True


def test_package_detail_includes_availability():
    headers = _auth()
    response = client.get("/api/v1/packages/numpy", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["runtime_preinstalled"] is True
    assert body["baked_version"] == "1.24.4"
    assert body["import_name"] == "numpy"
    assert body["catalogue_available"] is True


def test_rejects_incompatible_baked_version():
    headers = _auth()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": f"Bad pin {uuid4().hex[:6]}"},
    ).json()
    job = client.post(
        f"/api/v1/projects/{project['id']}/dependencies/install",
        headers=headers,
        json={"package_name": "numpy", "version": "1.23.5"},
    )
    assert job.status_code == 202
    body = job.json()
    assert body["status"] == "failed"
    assert "baked pin" in (body["message"] or "").lower()
    detail = client.get(f"/api/v1/projects/{project['id']}", headers=headers).json()
    assert detail["dependency_count"] == 0


def test_duplicate_install_is_idempotent():
    headers = _auth()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": f"Dup {uuid4().hex[:6]}"},
    ).json()
    first = client.post(
        f"/api/v1/projects/{project['id']}/dependencies/install",
        headers=headers,
        json={"package_name": "numpy", "version": "1.24.4"},
    ).json()
    assert first["status"] in ("succeeded", "conflict")
    second = client.post(
        f"/api/v1/projects/{project['id']}/dependencies/install",
        headers=headers,
        json={"package_name": "numpy", "version": "1.24.4"},
    ).json()
    assert second["status"] == "succeeded"
    assert second["details"].get("duplicate") is True
    detail = client.get(f"/api/v1/projects/{project['id']}", headers=headers).json()
    assert detail["dependency_count"] == 1


def test_remove_dependency_and_isolation():
    a = _auth()
    b = _auth()
    project = client.post(
        "/api/v1/projects",
        headers=a,
        json={"name": f"Iso {uuid4().hex[:6]}"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/dependencies/install",
        headers=a,
        json={"package_name": "requests", "version": "2.31.0"},
    )
    denied = client.delete(
        f"/api/v1/projects/{project['id']}/dependencies/requests",
        headers=b,
    )
    assert denied.status_code == 403
    removed = client.delete(
        f"/api/v1/projects/{project['id']}/dependencies/requests",
        headers=a,
    )
    assert removed.status_code == 200
    assert removed.json()["dependency_count"] == 0


def test_version_listing():
    headers = _auth()
    response = client.get("/api/v1/packages/pandas/versions", headers=headers)
    assert response.status_code == 200
    versions = {v["version"] for v in response.json()["versions"]}
    assert "2.0.3" in versions


def test_jwt_required_for_package_ops():
    assert client.get("/api/v1/packages/search").status_code in (401, 403)
    assert client.get("/api/v1/packages/runtime").status_code in (401, 403)
