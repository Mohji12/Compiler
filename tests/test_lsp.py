"""Language server ticket auth and status tests."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from scripts.seed_package_catalogue import main as seed_catalogue

client = TestClient(app)


def setup_module():
    seed_catalogue()


def _auth():
    email = f"lsp_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_lsp_status_requires_auth():
    assert client.get("/api/v1/lsp/status").status_code == 401


def test_lsp_ticket_requires_project_ownership():
    a = _auth()
    b = _auth()
    project = client.post(
        "/api/v1/projects",
        headers=a,
        json={"name": "LSP Project"},
    ).json()

    denied = client.post(
        "/api/v1/lsp/ticket",
        headers=b,
        json={"project_id": project["id"]},
    )
    assert denied.status_code == 403

    ok = client.post(
        "/api/v1/lsp/ticket",
        headers=a,
        json={"project_id": project["id"]},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["ticket"]
    assert body["ws_path"] == "/api/v1/lsp/ws"
    assert "pyright_available" in body


def test_lsp_status_shape():
    headers = _auth()
    response = client.get("/api/v1/lsp/status", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "pyright_available" in data
    assert "active_sessions" in data
    assert isinstance(data["notes"], list)
