# Docker Build Report (Phase 14)

**Date:** 2026-12-12  
**Version tag:** `0.1.0`

## Images built

| Image | Tag | Size (docker images) | Result |
|-------|-----|----------------------|--------|
| `btccode/backend` | 0.1.0 | 585MB | Built |
| `btccode/frontend` | 0.1.0 | 75MB | Built |
| `btccode/language-server` | 0.1.0 | 398MB | Built |
| `btccode/package-worker` | 0.1.0 | 357MB | Built |
| `btccode/proxy` | 0.1.0 | 73.4MB | Built |

## Build notes

- Initial backend failure: `pyright-langserver --version` exits non-zero — fixed by verifying binary presence + `pyright --version`.
- Frontend/nginx non-root + read-only FS required temp paths under `/tmp` and tmpfs uid mapping.
- MySQL 8.4 rejects `--default-authentication-plugin` — removed from staging Compose.
- `CORS_ORIGINS` comma-separated env requires pydantic-settings `NoDecode` for list fields.

## Commands used

```powershell
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging build
```

Images were **not** pushed to any registry (Phase 14 restriction).
