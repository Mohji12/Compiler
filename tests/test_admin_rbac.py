"""Super Admin RBAC, suspension, revocation, and privilege isolation tests."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.services.auth_service import create_super_admin, issue_access_token

client = TestClient(app)


def _register_developer():
    email = f"dev_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Dev"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    return email, {"Authorization": f"Bearer {token}"}


def _admin_headers():
    db = SessionLocal()
    try:
        admin = create_super_admin(
            db,
            email=f"admin_{uuid4().hex[:10]}@example.com",
            password="Password123!",
            full_name="Platform Admin",
        )
        return {"Authorization": f"Bearer {issue_access_token(admin)}"}, admin.id
    finally:
        db.close()


def test_registration_never_creates_superuser():
    email = f"plain_{uuid4().hex[:10]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Nope",
            "is_superuser": True,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["is_superuser"] is False


def test_developer_cannot_access_admin_endpoints():
    _, headers = _register_developer()
    forbidden = [
        "/api/v1/admin/overview",
        "/api/v1/admin/developers",
        "/api/v1/admin/applications",
        "/api/v1/admin/api-keys",
        "/api/v1/admin/executions",
        "/api/v1/admin/plans",
        "/api/v1/admin/audit-logs",
        "/api/v1/admin/infrastructure",
    ]
    for path in forbidden:
        response = client.get(path, headers=headers)
        assert response.status_code == 403, path


def test_admin_overview_and_developer_management():
    admin_headers, _ = _admin_headers()
    email, _ = _register_developer()

    overview = client.get("/api/v1/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    data = overview.json()
    assert "total_developers" in data
    assert "success_rate" in data
    assert "password" not in data
    assert "password_hash" not in data

    listed = client.get(
        "/api/v1/admin/developers",
        headers=admin_headers,
        params={"search": email},
    )
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert len(items) >= 1
    target = next(item for item in items if item["email"] == email)
    assert "password_hash" not in target

    suspend = client.patch(
        f"/api/v1/admin/developers/{target['id']}/activation",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert suspend.status_code == 200
    assert suspend.json()["is_active"] is False

    login_blocked = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert login_blocked.status_code in (401, 403)

    reactivate = client.patch(
        f"/api/v1/admin/developers/{target['id']}/activation",
        headers=admin_headers,
        json={"is_active": True},
    )
    assert reactivate.status_code == 200
    assert reactivate.json()["is_active"] is True


def test_admin_api_key_revocation_masks_secrets():
    admin_headers, _ = _admin_headers()
    _, headers = _register_developer()

    app_resp = client.post(
        "/api/v1/clients",
        headers=headers,
        json={"name": f"App {uuid4().hex[:6]}"},
    )
    assert app_resp.status_code == 201
    client_id = app_resp.json()["id"]

    key_resp = client.post(
        f"/api/v1/clients/{client_id}/api-keys",
        headers=headers,
        json={"name": "ops"},
    )
    assert key_resp.status_code == 201
    raw_key = key_resp.json()["api_key"]
    key_id = key_resp.json()["id"]

    listed = client.get("/api/v1/admin/api-keys", headers=admin_headers)
    assert listed.status_code == 200
    payload = listed.json()
    assert "items" in payload
    for item in payload["items"]:
        assert "key_hash" not in item
        assert "api_key" not in item
        assert item["masked_key"]
        assert raw_key not in item["masked_key"]

    revoke = client.post(
        f"/api/v1/admin/api-keys/{key_id}/revoke",
        headers=admin_headers,
    )
    assert revoke.status_code == 200

    denied = client.post(
        "/api/v1/developer/execute",
        headers={"X-API-Key": raw_key},
        json={"language_id": 71, "source_code": "print(1)", "stdin": ""},
    )
    assert denied.status_code == 401


def test_admin_plan_crud_and_audit_log():
    admin_headers, _ = _admin_headers()
    slug = f"plan-{uuid4().hex[:8]}"
    created = client.post(
        "/api/v1/admin/plans",
        headers=admin_headers,
        json={
            "name": "Admin Test Plan",
            "slug": slug,
            "description": "Integration test plan",
            "daily_execution_limit": 50,
            "monthly_execution_limit": 500,
            "rate_limit_per_minute": 10,
            "is_active": True,
        },
    )
    assert created.status_code == 201
    plan_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/admin/plans/{plan_id}",
        headers=admin_headers,
        json={"daily_execution_limit": 75},
    )
    assert updated.status_code == 200
    assert updated.json()["daily_execution_limit"] == 75

    audits = client.get(
        "/api/v1/admin/audit-logs",
        headers=admin_headers,
        params={"search": "admin.plan"},
    )
    assert audits.status_code == 200
    assert audits.json()["total"] >= 1
