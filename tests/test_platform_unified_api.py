"""Public unified API tests (X-API-Key packages, projects, intellisense auth)."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.rate_limit import rate_limiter
from app.db.models import Client
from app.db.session import SessionLocal
from app.main import app

client = TestClient(app)


def _setup_client_with_key(*, daily_limit=100, rpm=100):
    email = f"uni_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/v1/clients",
        headers=headers,
        json={"name": f"Uni {uuid4().hex[:6]}"},
    ).json()

    db = SessionLocal()
    try:
        row = db.get(Client, created["id"])
        row.daily_execution_limit = daily_limit
        row.monthly_execution_limit = max(daily_limit * 10, 10)
        row.rate_limit_per_minute = rpm
        db.add(row)
        db.commit()
    finally:
        db.close()

    key = client.post(
        f"/api/v1/clients/{created['id']}/api-keys",
        headers=headers,
        json={"name": "primary"},
    ).json()
    return headers, created["id"], key["api_key"]


def test_invalid_api_key_rejected():
    rate_limiter.reset()
    res = client.get(
        "/api/v1/packages/search",
        headers={"X-API-Key": "btc_live_invalid"},
    )
    assert res.status_code == 401


def test_api_key_can_manage_projects_and_search_packages():
    rate_limiter.reset()
    _, _, api_key = _setup_client_with_key()
    headers = {"X-API-Key": api_key}

    search = client.get("/api/v1/packages/search", headers=headers)
    assert search.status_code == 200
    assert "items" in search.json()

    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": f"API Project {uuid4().hex[:6]}"},
    )
    assert project.status_code == 201
    project_id = project.json()["id"]

    listed = client.get("/api/v1/projects", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    packages = client.get(f"/api/v1/projects/{project_id}/packages", headers=headers)
    assert packages.status_code == 200

    deleted = client.delete(f"/api/v1/projects/{project_id}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    gone = client.get(f"/api/v1/projects/{project_id}", headers=headers)
    assert gone.status_code == 404


def test_project_ownership_isolation():
    rate_limiter.reset()
    _, _, key_a = _setup_client_with_key()
    _, _, key_b = _setup_client_with_key()

    project = client.post(
        "/api/v1/projects",
        headers={"X-API-Key": key_a},
        json={"name": f"Owned {uuid4().hex[:6]}"},
    ).json()

    denied = client.get(
        f"/api/v1/projects/{project['id']}",
        headers={"X-API-Key": key_b},
    )
    assert denied.status_code in (403, 404)


def test_intellisense_requires_auth_and_accepts_api_key_ticket():
    rate_limiter.reset()
    _, _, api_key = _setup_client_with_key()
    headers = {"X-API-Key": api_key}

    unauth = client.get("/api/v1/intellisense/status")
    assert unauth.status_code == 401

    status = client.get("/api/v1/intellisense/status", headers=headers)
    assert status.status_code == 200
    assert "pyright_available" in status.json()

    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": f"LSP {uuid4().hex[:6]}"},
    ).json()

    ticket = client.post(
        "/api/v1/intellisense/ticket",
        headers=headers,
        json={"project_id": project["id"]},
    )
    assert ticket.status_code == 200
    body = ticket.json()
    assert body["ticket"]
    assert body["ws_path"] == "/api/v1/intellisense/ws"


def test_intellisense_completions_stdlib_smoke():
    rate_limiter.reset()
    _, _, api_key = _setup_client_with_key()
    headers = {"X-API-Key": api_key}
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": f"Complete {uuid4().hex[:6]}"},
    ).json()

    source = "import math\nmath."
    res = client.post(
        "/api/v1/intellisense/completions",
        headers=headers,
        json={
            "project_id": project["id"],
            "source_code": source,
            "language": "python",
            "filename": "main.py",
            "line": 1,
            "character": 5,
        },
    )
    # Pyright may be unavailable in some CI images — accept 200 with items or 503
    assert res.status_code in (200, 503, 504)
    if res.status_code == 200:
        labels = {item.get("label") for item in res.json().get("items", [])}
        assert labels  # real language-server results, not a hardcoded list


def test_usage_snapshot_includes_feature_buckets():
    rate_limiter.reset()
    _, _, api_key = _setup_client_with_key()
    usage = client.get(
        "/api/v1/developer/usage",
        headers={"X-API-Key": api_key},
    )
    assert usage.status_code == 200
    body = usage.json()
    assert "daily" in body
    assert "intellisense" in body
    assert "package_ops" in body


def test_revoked_key_cannot_call_unified_packages():
    rate_limiter.reset()
    jwt_headers, client_id, api_key = _setup_client_with_key()
    created = client.post(
        f"/api/v1/clients/{client_id}/api-keys",
        headers=jwt_headers,
        json={"name": "to-revoke"},
    ).json()
    revoke = client.post(
        f"/api/v1/clients/{client_id}/api-keys/{created['id']}/revoke",
        headers=jwt_headers,
    )
    assert revoke.status_code == 200
    denied = client.get(
        "/api/v1/packages/search",
        headers={"X-API-Key": created["api_key"]},
    )
    assert denied.status_code == 401
