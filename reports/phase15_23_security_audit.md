# Phase 15.23 — Comprehensive security audit

**Date:** 2026-12-22  
**Scope:** App tier, execution engines, Docker/Nginx, developer APIs/SDKs, local authorized tests  
**Not performed:** AWS live SG/IAM changes, sandbox escape attempts, public internet attacks, Trivy/Gitleaks (tools absent)

## Trust boundaries

```
Internet → (ALB/TLS) → Nginx proxy → FastAPI / Frontend
                              ↓
              MySQL/Redis (data net, internal)
                              ↓
              Enhanced Python (compiler net) | Judge0 (host private)
                              ↓
              language-server / package-worker (restricted nets)
```

**Sensitive assets:** JWT secret, DB credentials, API key hashes, Judge0 auth token, customer source/projects, usage data.

**Exposed interfaces (intended):** HTTPS UI + `/api/*` via proxy.  
**Must stay private:** MySQL, Redis, Judge0 `:2358`, Enhanced `:8090`, LSP `:3001`.

## Control summary

| Area | Assessment |
|------|------------|
| JWT | HS256 Argon2 passwords; 60m access; no refresh/revoke |
| API keys | High-entropy; SHA-256 at rest; revoke/expire/rotate; no scopes |
| Multi-tenant | Developer submissions + projects owned; IntelliSense ownership fixed this phase |
| Judge0 | Limits present; privileged workers — not public-ready |
| Enhanced | Rlimits/read-only good; network isolation incomplete |
| Packages | Approved catalogue → analysis venv; not FastAPI image |
| LSP | One-time tickets; path checks; session per user |
| Rate limits | Exec/intellisense/package + **new auth limits**; still in-process |
| Docker app | Non-root, cap_drop ALL, no docker.sock |
| Nginx | Security headers; CSP for Monaco; docs can be disabled |

## Hardening applied this phase

1. Authenticated `GET /api/v1/submissions/{token}` (`PlatformAuth`)
2. Login/register rate limits (IP + email hash)
3. IntelliSense REST project ownership via `_get_owned_project`
4. Production compose default `ENABLE_API_DOCS=false`
5. Security regression tests `tests/test_security_phase15_23.py`

## Tests run (actual)

```
pytest tests/test_security_phase15_23.py tests/test_platform_auth.py -q
→ 7 passed
```

## Production recommendation

See `reports/phase15_23_production_readiness.md` → **NO-GO** for public untrusted execution.
