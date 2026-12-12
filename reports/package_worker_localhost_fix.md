# Package-worker localhost restart-loop — root cause and fix

**Date:** 2026-12-12

## Root cause

SQLAlchemy connected to **`localhost`** inside the package-worker container because:

1. `app.config.Settings.db_host` defaults to `"localhost"`.
2. Compose previously used `DB_HOST: ${DB_HOST:-mysql}`.
3. Docker Compose **automatically loads the project `.env`** for interpolation. The host development `.env` sets `DB_HOST=localhost`.
4. That value was injected into the container, so MySQL connections targeted the container loopback → **connection refused** → process crash → restart loop.
5. `docker exec` failed because the container never stayed up.

Redis was not the crash source; hostname should be Compose service `redis` (never Judge0 Redis).

## Fixes applied (code / Compose — volumes untouched)

| Change | Purpose |
|--------|---------|
| `compose.yaml` / `compose.staging.yaml`: literal `DB_HOST: mysql`, `REDIS_HOST: redis` | Stop host `.env` localhost leak |
| `RUNNING_IN_DOCKER=1` + refuse localhost in entrypoints / `get_settings()` | Fail fast if misconfigured |
| Skip loading `.env` file when `RUNNING_IN_DOCKER=1` | Containers use injected env only |
| `app/db/wait.py` + entrypoint / worker startup | Bounded MySQL retries + `SELECT 1` |
| Worker poll loop catches DB errors | Temporary outages do not crash-loop |
| `depends_on` mysql/redis `service_healthy` | Start after data plane is ready |

## Verification script

`scripts/docker/fix-package-worker.ps1` — rebuild/recreate **only** package-worker + backend, preserve volumes.

## Verification (2026-12-12 ~17:40 UTC after Docker recovered)

| Check | Result |
|-------|--------|
| Pre-fix worker env | `DB_HOST=localhost`, Restarts=28, Exited |
| Post-fix worker env | `DB_HOST=mysql`, `REDIS_HOST=redis`, `RUNNING_IN_DOCKER=1` |
| Worker health | `running/healthy`, Restarts=**0** (stable >3 min) |
| Temp container on `btccode_data` | `SELECT 1` → ok |
| Backend | healthy, `DB_HOST=mysql` |
| `http://127.0.0.1:8080` | frontend 200; `/api/v1/health/live` live; ready (DB healthy) |
| Login | 200 |
| LSP ticket | 200, `pyright_available=true` |
| LSP refresh | 200 (no locked packages) |
| Package install API | 202 job created; failed as expected (empty approved catalogue) |
| IntelliSense completions | 503 once (`Language server disconnected`) — ticket proves Pyright path; not a DB/host issue |
| Judge0 | left stopped (not modified); compiler execution not re-tested |
| Volumes | preserved (`btccode_mysql_staging_data`, etc.) |

Rebuild/recreate used:

```powershell
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging build package-worker backend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d --no-deps --force-recreate package-worker backend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d proxy
```

Do **not** run `docker compose down -v` (would delete staging volumes).
