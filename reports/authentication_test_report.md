# Authentication & Authorization Test Report

**Source:** `tests/test_platform_auth.py`, `tests/test_admin_rbac.py`, `tests/test_platform_api_keys.py`, `tests/test_platform_unified_api.py`  
**Final pytest run:** **84 passed** (backend + Python SDK unit)

## Passed (automated)

- Registration / login / JWT `/auth/me`
- Invalid credentials rejection (covered in platform auth suite)
- Super Admin vs developer RBAC on `/admin/*`
- API key create/list (masked), revoke, rotate (after Phase 13 fix using `/usage` instead of Judge0-backed `/languages`)
- Invalid API key → 401
- Project ownership isolation between API-key clients
- Studio `/execute` requires JWT (covered historically in suite)

## Failed then fixed

| Test | Cause | Fix |
|------|-------|-----|
| `test_rotate_api_key_revokes_old_and_returns_new` | Asserted 200 on `/developer/languages` while Judge0 unhealthy → 503 | Use `/developer/usage` |
| `test_concurrent_quota_enforcement` | Nested per-thread Judge0 mocks raced | Single shared mock |

## Skipped / not automated here

- Explicit expired JWT crafting matrix beyond suite coverage
- Cookie CSRF (API uses Bearer/API key; N/A for cookie sessions)
- Full logout token denylist (stateless JWT; logout is client-side)

## Verdict

Auth/RBAC/API-key paths are **functionally covered** by pytest. Tenant isolation for projects is **verified** in unified API tests.
