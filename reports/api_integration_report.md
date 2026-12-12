# API Integration Report

## Live health (2026-12-12)

```json
{"backend_status":"healthy","judge0_status":"unhealthy","languages_count":0}
```

`X-Request-ID` response header confirmed present after middleware deploy.

## Automated API tests

- Full suite: **84 passed** (includes developer execute with mocked Judge0, packages, LSP, unified API, admin RBAC, API keys).
- OpenAPI inventory previously captured: 71 paths (`data/openapi-snapshot.json`).

## Blocked live calls

- Dynamic language listing / real Judge0 execute: **blocked** (Judge0 unhealthy).
- Do not treat mocked execute tests as live compiler verification.

## Auth surfaces

| Surface | Auth |
|---------|------|
| `/api/v1/developer/*` | `X-API-Key` |
| `/api/v1/packages|projects|intellisense|lsp` | JWT or `X-API-Key` |
| `/api/v1/execute` (studio) | JWT |
| `/api/v1/submissions/{token}` GET | Unauthenticated token poll (known risk — see security) |
