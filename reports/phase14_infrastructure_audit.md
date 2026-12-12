# Phase 14 — Infrastructure Audit

**Date:** 2026-03-12  
**Project:** btcCode Studio (`E:\compiler-backend`)  
**Judge0 (external):** `E:\judge0-local\judge0-v1.13.1` → `http://localhost:2358`

## 1. Executive summary

The application stack had **no application Dockerfiles or Compose files** prior to Phase 14. Local development used host Python (`run.py` / Uvicorn reload), Vite (`5173`), MySQL on the host, and a separately managed Judge0 Compose stack. Frontend production API base already defaults to relative `/api/v1`, which is suitable for same-origin Nginx reverse proxy.

Reusable assets: pinned `requirements.txt`, `frontend/package-lock.json`, Alembic migrations, existing structured logging and `/api/v1/health`, Judge0 Compose (must not be overwritten).

## 2. Service inventory

| Service | Role | Startup (dev) | Internal port | Persistent storage | External publish (target) |
|---------|------|---------------|---------------|--------------------|---------------------------|
| FastAPI backend | Auth, CaaS, packages, LSP WS gateway, dashboards APIs | `uvicorn app.main:app` via `run.py` (reload) | 8000 | `data/lsp-workspaces/` (analysis workspaces); DB; optional Redis | No — via reverse proxy only |
| React frontend | Developer / Super Admin / Studio UI | `npm run dev` (Vite) | 5173 → static via Nginx | None (static assets in image) | Via reverse proxy `/` |
| Nginx reverse proxy | Single ingress, SPA, WS upgrade | (new) | 80 | None | `127.0.0.1:8080` staging |
| Pyright language analysis | Stdio LSP spawned by FastAPI | `language-server/.venv` pyright | N/A (stdio) | Shared analysis workspaces | No public exposure |
| Package / dependency prep | Lock validation + analysis-venv pip | In-process via FastAPI `lsp_service` / `package_service` | Worker (new) | Approved wheel cache + analysis venvs | No public exposure |
| MySQL | Application data | Host MySQL | 3306 | DB volume (staging container) | Never public |
| Redis (app) | Future rate limits / queues / session metadata | Not wired in app yet (in-process limits) | 6379 | Optional AOF/RDB | Never public |
| Judge0 | Code execution | Separate Compose at `judge0-local` | 2358 | Judge0 volumes (external) | Never public; private network / host gateway |

## 3. Existing deployment artifacts

| Artifact | Status |
|----------|--------|
| Root `Dockerfile` | **Missing** (create) |
| `frontend/Dockerfile` | **Missing** (create) |
| Language-server Dockerfile | **Missing** (create) |
| Package-worker Dockerfile | **Missing** (create) |
| `compose.yaml` / staging / production | **Missing** (create) |
| Nginx configs | **Missing** (create) |
| `.env.example` | Present (dev-oriented; extend with staging/production templates — **do not overwrite `.env`**) |
| Judge0 `docker-compose.yml` + `judge0.conf` | Present externally — **reuse as-is; do not modify** |
| Alembic | Present — reuse `alembic upgrade head` |
| Phase 13 security/performance reports | Present under `reports/` — production not claimed ready |

## 4. Backend

- **Entry point:** `app.main:app` (confirmed).
- **Dev runner:** `run.py` binds `127.0.0.1:8000`, `reload=True` — unsuitable for containers; production uses Uvicorn without reload, env-driven workers.
- **Dependencies:** `requirements.txt` (pinned versions including FastAPI 0.167, Uvicorn 0.56, SQLAlchemy, PyMySQL, PyJWT, argon2, httpx).
- **Config:** `app/config.py` via pydantic-settings; env names `JUDGE0_URL`, `JUDGE0_API_KEY`, `DB_*`, `JWT_*`, `CORS_ORIGINS`, etc.
- **Health:** `GET /api/v1/health` (includes Judge0). Need separate liveness vs readiness.
- **Logs:** `app/logger.py` structured + sensitive-data filter; request IDs via middleware.

## 5. Frontend

- **Stack:** React + Vite 8 + Tailwind 4 + Monaco.
- **API base:** `VITE_API_BASE_URL` defaults to `/api/v1` (`frontend/src/services/apiClient.js`) — **do not bake `localhost:8000` into production builds**.
- **Dev proxy:** Vite proxies `/api` → `VITE_API_PROXY_TARGET` (default `http://127.0.0.1:8000`) including WebSockets.
- **Lockfile:** `frontend/package-lock.json` present → use `npm ci`.
- **Routes requiring SPA fallback:** dashboards, studio, auth, integrations, nested paths.

## 6. Language server / IntelliSense

- FastAPI owns authenticated WebSocket gateways:
  - `/api/v1/lsp/ws`
  - `/api/v1/intellisense/ws`
- Spawns `pyright-langserver --stdio` from `language-server/.venv` or PATH (`app/services/lsp_service.py`).
- Workspaces under `data/lsp-workspaces/user_{id}/project_{id}` with `.analysis-venv`.
- Containerization: dedicated image with pinned Pyright; health/readiness sidecar; **do not expose raw Pyright**; WS remains behind Nginx → backend.

## 7. Package / dependency service

- Package policy, lockfiles, and install jobs live in FastAPI (`package_service`).
- Analysis installs (`refresh_project_packages`) run pip into project `.analysis-venv` — **not** into the FastAPI runtime venv and **not** Judge0.
- Isolation gap: today analysis pip can run in the API process. Phase 14 adds a **package-worker** container sharing workspace volume for analysis installs; FastAPI must not install user packages into the API image layers.
- Blocker if worker cannot share DB + workspace safely: document rather than mount Docker socket / privileged mode.

## 8. Redis

- Application rate limits/quotas are **in-process / DB-backed** (Phase 13).
- Judge0 has its own Redis — **must remain separate**.
- Compose provisions optional **app Redis** for future distributed limits/queues; do not claim Redis-backed rate limiting until wired.

## 9. Judge0 integration

- Working local API: `http://localhost:2358` with auth token in host `.env`.
- Containers cannot use `localhost` for the Windows host; use `host.docker.internal` (Docker Desktop) or a shared private network.
- **Do not** overwrite Judge0 Compose/`judge0.conf`.
- Unofficial local Judge0 image is **not** production-approved execution; see `reports/aws_deployment_preparation.md` execution architecture section.
- External untrusted code execution remains gated pending separate security review.

## 10. Database

- MySQL via SQLAlchemy + Alembic; charset `utf8mb4`.
- Dev often uses `DB_USER=root` — staging/production must use a dedicated app user.
- Staging: dedicated MySQL container + volume; never auto-restore over the existing host database.
- Production path: external managed MySQL (RDS) via env.

## 11. Environment / secrets

- Existing `.env` must **not** be overwritten.
- Templates: `.env.example` (extend carefully), `.env.staging.example`, `.env.production.example`.
- No secrets in images; fail closed if production secrets missing/default.

## 12. Reuse recommendations

1. Keep Judge0 stack external and configurable via `JUDGE0_URL`.
2. Keep relative `/api/v1` frontend default.
3. Keep Alembic as sole migration path.
4. Keep FastAPI as IntelliSense/LSP WebSocket gateway (Nginx upgrades only).
5. Create new Docker/Nginx/Compose assets under repo root and `deployment/`.

## 13. Risks and blockers (pre-implementation)

| Item | Severity | Notes |
|------|----------|-------|
| No app container images yet | High | Addressed in Phase 14 |
| Judge0 host networking from containers | Medium | `host.docker.internal` / private network |
| Package analysis still needs filesystem isolation | Medium | Shared volume + non-root; not a full sandbox |
| Redis not consumed by app | Low | Provision only; document |
| Unofficial Judge0 for production | High | Separate production execution review required |
| Phase 13: not production-ready | High | Docker packaging ≠ production security clearance |

## 14. Phase 14 implementation plan (post-audit)

1. Dockerfiles: backend, frontend, language-server, package-worker + dockerignores  
2. Nginx reverse proxy  
3. Compose base / staging / production  
4. Env templates, migration/backup scripts, health live/ready  
5. Build images, local staging on `127.0.0.1:8080`, reports
