"""Package catalogue, project ownership and install-job tests."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from scripts.seed_package_catalogue import main as seed_catalogue

client = TestClient(app)


def setup_module():
    seed_catalogue()


def _auth_headers():
    email = f"pkg_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Pkg Dev"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_search_approved_packages():
    headers = _auth_headers()
    response = client.get("/api/v1/packages/search", headers=headers)
    assert response.status_code == 200
    names = {item["name"] for item in response.json()["items"]}
    assert "numpy" in names
    assert "pandas" in names
    assert "requests" in names


def test_project_ownership_isolation():
    a = _auth_headers()
    b = _auth_headers()
    created = client.post(
        "/api/v1/projects",
        headers=a,
        json={"name": "Alice Project"},
    )
    assert created.status_code == 201
    project_id = created.json()["id"]

    denied = client.get(f"/api/v1/projects/{project_id}", headers=b)
    assert denied.status_code == 403


def test_install_locks_manifest_without_claiming_runtime():
    headers = _auth_headers()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": f"Deps {uuid4().hex[:6]}"},
    ).json()

    job = client.post(
        f"/api/v1/projects/{project['id']}/dependencies/install",
        headers=headers,
        json={"package_name": "numpy", "version": "1.24.4"},
    )
    assert job.status_code == 202
    body = job.json()
    assert body["status"] in ("succeeded", "conflict")
    assert body["runtime_ready"] is False
    assert body["details"]["pip_executed"] is False

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=headers).json()
    assert detail["dependency_count"] == 1
    assert detail["dependencies"][0]["locked_version"] == "1.24.4"
    assert detail["dependencies"][0]["runtime_ready"] is False

    req = client.get(f"/api/v1/projects/{project['id']}/requirements", headers=headers)
    assert req.status_code == 200
    assert "numpy==1.24.4" in req.json()["content"]


def test_rejects_arbitrary_package_url():
    headers = _auth_headers()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Bad URL"},
    ).json()
    response = client.post(
        f"/api/v1/projects/{project['id']}/dependencies/install",
        headers=headers,
        json={"package_name": "git+https://evil.example/repo.git"},
    )
    assert response.status_code == 400


def test_unsupported_package_fails_job():
    headers = _auth_headers()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Unknown pkg"},
    ).json()
    job = client.post(
        f"/api/v1/projects/{project['id']}/dependencies/install",
        headers=headers,
        json={"package_name": "not-a-real-approved-package-xyz"},
    )
    assert job.status_code == 202
    assert job.json()["status"] == "failed"
