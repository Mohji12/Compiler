# Phase 13 — Project Audit

**Date:** 2026-12-12  
**Method:** Filesystem + OpenAPI snapshot + live `GET /api/v1/health` + pytest

## Completed (verified present in codebase)

| Area | Status |
|------|--------|
| FastAPI `/api/v1` (auth, clients, API keys, developer CaaS, dashboard, admin, packages, projects, LSP, IntelliSense) | Implemented |
| MySQL + SQLAlchemy + Alembic (4 revisions) | Implemented |
| JWT + Argon2 + hashed `X-API-Key` | Implemented |
| Studio JWT execute + developer API-key execute | Implemented |
| Package catalogue / lockfiles / analysis venv IntelliSense | Implemented |
| Pyright WS + REST IntelliSense | Implemented |
| Developer + Super Admin React dashboards | Implemented |
| Local SDKs (`btccode`, `@btccode/sdk`, `@btccode/react`) + artifacts | Implemented |
| Request body size limit + sensitive log filter | Implemented |
| `X-Request-ID` middleware (added in Phase 13) | Implemented |

## Incomplete / blocked

| Item | Notes |
|------|-------|
| Judge0 local availability | Live health: `judge0_status=unhealthy`, `languages_count=0` |
| Enhanced Python runtime with third-party imports in Judge0 | Disabled by design |
| Distributed rate limiting / Redis | In-process limiter only |
| PostgreSQL | Not used (MySQL) |
| Playwright e2e suite | Dependency only; no config/tests |
| Public SDK publication | Explicitly not done |
| AWS / Docker Compose production packaging | Not present |
| Request correlation was missing | Fixed this phase |

## Duplicate / drift

- Dual surfaces: studio JWT (`/execute`) vs developer (`/developer/*`) — intentional
- Legacy `sdk/` pointer vs `sdks/` packages
- `.env.example` missing some `lsp_*` / intellisense quota settings present in `Settings`

## Production blockers (application-level)

1. **Judge0 unhealthy** on local host — compiler language matrix cannot be fully verified live.
2. **Unofficial Judge0 image** not production-safe for untrusted code.
3. **In-process rate limits** will not enforce correctly across multiple workers.
4. **No automated Playwright** coverage for dashboards.
5. **Monaco/DOMPurify npm advisories** (see security report).
6. **No isolated CI test DB** wired by default (tests use configured app DB via settings).
