# Phase 17 — Embeddable Compiler Widget Completion Report

**Date:** 2026-12-22  
**Project:** btcCode Studio (`E:\compiler-backend` / Mohji12/Compiler)  
**Status:** Implementation complete for core embed surface; **not auto-deployed**. Public untrusted execution remains **NO-GO** (Phase 15.23).

---

## 1. Implementation architecture

```
Host app backend (X-API-Key)
  └─ POST /api/v1/embed/sessions  →  short-lived embsess_* (bound to exact origin)
        │
Browser host page
  └─ iframe /embed/{public_id}#session=…   (token in fragment; stripped from history)
        │
Embed SPA (no dashboard chrome)
  ├─ GET  /embed/widget/config|languages|runtimes   (X-Embed-Session)
  ├─ POST /embed/widget/execute                     → developer_execute (existing engines)
  ├─ POST /embed/widget/intellisense/ticket         → Pyright ticket (owner project workspace)
  └─ postMessage ↔ host (validated origins, no wildcard)

Dashboard JWT
  └─ Embed Manager CRUD configs + allowed origins
```

**Primary authz:** hashed short-lived session token + origin allowlist at mint time + caller Origin must be authorized parent **or** studio SPA origin.  
**Secondary:** nginx `/embed` omits `X-Frame-Options: SAMEORIGIN`; CSP `frame-ancestors` should be tightened at edge.

---

## 2. Modified and created files

### Backend
- `app/db/models/embed.py` — EmbedConfiguration, EmbedAllowedOrigin, EmbedSession
- `app/db/models/client.py` — `embed_configurations` relationship
- `alembic/versions/c5e93f2b0d11_embed_configurations.py`
- `app/schemas/embed.py`
- `app/services/embed_service.py`
- `app/api/v1/embed.py`
- `app/api/v1/router.py` — include embed router

### Frontend
- `frontend/src/pages/Embed.jsx` — standalone widget UI
- `frontend/src/pages/developer/EmbedManager.jsx`
- `frontend/src/services/embedApi.js`
- `frontend/src/routes/AppRoutes.jsx` — `/embed/:publicId`, `/dashboard/embeds`
- `frontend/src/components/dashboard/Sidebar.jsx` — Embed Manager nav
- `frontend/src/layouts/DeveloperLayout.jsx` — TITLE_MAP
- `frontend/src/hooks/usePyrightIntelliSense.js` — `ticketProvider`
- `frontend/src/services/lspClient.js` — optional ticket provider

### SDKs
- `sdks/embed-js/` — `@btccode/embed` 0.1.0 (private)
- `sdks/embed-react/` — `@btccode/embed-react` 0.1.0 (private)

### Samples / docs / nginx
- `examples/embed-lms/`, `examples/embed-client/`, `examples/embed-unauthorized/`, `examples/embed-demos/README.md`
- `docs/EMBED.md`
- `deployment/nginx/default.conf` — `/embed` location
- `tests/test_embed_phase17.py`
- `reports/phase17_completion_report.md` (this file)

---

## 3. Database schema changes

Tables (migration `c5e93f2b0d11`):

| Table | Purpose |
|-------|---------|
| `embed_configurations` | White-label + feature flags + language allowlist + TTL |
| `embed_allowed_origins` | Exact origin allowlist (`scheme://host[:port]`), localhost flag |
| `embed_sessions` | Hashed token, authorized_origin, expiry, revoke, permissions JSON |

Apply: `alembic upgrade head` (preserve volumes; do not drop DB).

---

## 4. Embed API endpoint inventory

| Method | Path | Auth |
|--------|------|------|
| GET | `/embed/clients/{client_id}/configurations` | JWT + client role |
| POST | `/embed/clients/{client_id}/configurations` | JWT |
| PATCH | `/embed/configurations/{config_id}` | JWT |
| POST | `/embed/configurations/{config_id}/origins` | JWT |
| PATCH | `/embed/configurations/{config_id}/origins/{origin_id}?is_active=` | JWT |
| POST | `/embed/sessions` | `X-API-Key` |
| GET | `/embed/sessions/me` | `X-Embed-Session` |
| POST | `/embed/sessions/refresh` | `X-API-Key` + `X-Embed-Session` |
| POST | `/embed/sessions/revoke` | `X-Embed-Session` |
| GET | `/embed/widget/config` | `X-Embed-Session` |
| GET | `/embed/widget/csp` | `X-Embed-Session` |
| GET | `/embed/widget/languages` | `X-Embed-Session` |
| GET | `/embed/widget/runtimes` | `X-Embed-Session` |
| POST | `/embed/widget/execute` | `X-Embed-Session` |
| POST | `/embed/widget/intellisense/ticket` | `X-Embed-Session` |

---

## 5–6. JavaScript / React SDK documentation

See `docs/EMBED.md`, `sdks/embed-js/README.md`, `sdks/embed-react/README.md`.  
Packages are **private / unpublished** (do not `npm publish` without authorization).

---

## 7. Sample external applications

| Demo | Port | Role |
|------|------|------|
| `examples/embed-lms` | 5101 | Authorized LMS (FastAPI) |
| `examples/embed-client` | 5102 | Authorized partner (Node) |
| `examples/embed-unauthorized` | 5103 | Unauthorized framing UI |

Setup: `examples/embed-demos/README.md`. Use staging keys only.

---

## 8. Automated test results (executed)

| Suite | Result | Notes |
|-------|--------|-------|
| `pytest tests/test_embed_phase17.py` | **9 passed** | Origin normalize/assert, schema sanitization |
| `sdks/embed-js` `npm test` | **2 passed** | Rejects `btc_live_` keys; accepts session tokens |
| `sdks/embed-js` `npm run build` | **ok** | `tsc` |
| `sdks/embed-react` `npm run build` | **ok** | `tsc` |

**Not executed in this pass (do not claim pass):** live iframe against EC2, Judge0 execution from embed, Pyright NumPy/Pandas completion in iframe, unauthorized-domain E2E, multi-instance memory leak soak, Locust embed load.

---

## 9. EC2 deployment commands (manual — do not auto-run)

```bash
# On workstation
git push origin <branch>

# On EC2 (example paths — adjust)
cd /opt/btccode   # or your compose root
git pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml build backend frontend
docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm backend alembic upgrade head
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Smoke (after TLS/nginx)
curl -fsS https://compiler.example/healthz
curl -fsS -o /dev/null -w "%{http_code}\n" https://compiler.example/embed/emb_test
# Mint session from staging API key against allowlisted origin, then load iframe
```

**Env:** ensure `PUBLIC_BASE_URL` matches the public studio origin used by browsers.  
**Nginx:** deploy updated `deployment/nginx/default.conf` so `/embed` is not SAMEORIGIN-blocked.  
**Rollback:** redeploy previous image tags; `alembic downgrade -1` only if you accept dropping embed tables (prefer leave tables).

---

## 10. Integration documentation

Primary: [`docs/EMBED.md`](../docs/EMBED.md).

---

## 11. Remaining security and compatibility blockers

1. **Phase 15.23 NO-GO** — public untrusted execution / sandbox approval still required before open partner traffic.
2. **CSP `frame-ancestors *` on `/embed`** — temporary for multi-tenant partners; tighten per-config at edge using `frame_ancestors` from session create / `/widget/csp`.
3. **Per-embed `daily_execution_limit`** — stored in config/UI; hard per-config counter not fully wired (client quotas via `developer_execute` still apply).
4. **Embed IntelliSense isolation** — ticket uses client **owner’s first Python project** workspace (not a dedicated ephemeral per-external-user FS). Safe from arbitrary path escape via existing LSP guards, but not fully multi-tenant package isolation per embed user.
5. **Domain ownership verification** — allowlist is operator-managed exact origins; no DNS/HTTP challenge workflow yet.
6. **SDK not published** — intentional.
7. **Live EC2 / TLS / DNS** — Phase 16 prep only; not validated here.

---

## 12. Acceptance criteria checklist

| Criterion | Status |
|-----------|--------|
| Developers can create embed configs | Implemented (dashboard + API) |
| Authorized sites can load widget | Designed + samples; live E2E not run here |
| Unauthorized rejected | Origin allowlist at session mint; unit-tested |
| Short-lived sessions | Implemented (+ refresh/revoke/status) |
| Supported languages execute | Routes to existing engines; live exec not re-run |
| Enhanced Python | Same dispatch path |
| Package-aware IntelliSense | Ticket path wired; package autocomplete **not re-verified** in embed |
| Themes / branding | Config + widget UI |
| Host receives results | postMessage + SDK events |
| Usage / quotas | Client quotas on execute; embed-specific stats partial |
| Existing Studio operational | No removal of dashboard/auth/engines |

---

## Build notes

```powershell
cd E:\compiler-backend
python -m pytest tests/test_embed_phase17.py -q
cd sdks\embed-js; npm i; npm test; npm run build
cd ..\embed-react; npm i; npm run build
```
