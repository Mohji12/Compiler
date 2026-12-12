# Staging Integration Report (Phase 14)

**Entry point:** `http://127.0.0.1:8080` (loopback only)  
**Compose:** `compose.yaml` + `compose.staging.yaml` + `.env.staging`  
**Judge0 (external):** `E:\judge0-local\judge0-v1.13.1` → `http://127.0.0.1:2358` (backend uses `http://host.docker.internal:2358`)  
**Verified:** 2026-12-12

## Stack status

| Service | Health | Notes |
|---------|--------|-------|
| proxy | healthy | Published `127.0.0.1:8080->80` |
| frontend | healthy | SPA HTTP 200 |
| backend | healthy | Live + ready; Judge0 healthy |
| language-server | healthy | Private `:3001` |
| package-worker | healthy | `DB_HOST=mysql`; Restarts=0 |
| mysql | healthy | Volume `btccode_mysql_staging_data` |
| redis | healthy | Password required; not published |
| Judge0 server/workers/db/redis | up | Host stack; not modified |

## Feature matrix

| Feature | Test performed | Expected | Actual | Pass/Fail | Root cause / fix | Limitations |
|---------|----------------|----------|--------|-----------|------------------|-------------|
| Frontend | `GET /` | 200 SPA | 200 | Pass | — | — |
| Registration | `POST /api/v1/auth/register` | 201 | 201 (`staging14b_*`) | Pass | — | — |
| Login | `POST /api/v1/auth/login` | 200 JWT | 200 | Pass | — | — |
| Database | ready probe + login after restart | healthy | healthy | Pass | — | Staging volume only |
| Developer Dashboard | `GET /api/v1/dashboard/overview` | 200 KPIs | 200 | Pass | — | — |
| Super Admin Dashboard | Promote user + `GET /api/v1/admin/overview` + `/admin` SPA | 200 | 200 | Pass | Staging14 promoted via SQL (`is_superuser=1`); public register never creates admin | Bootstrap via `scripts/create_superadmin.py` for ops |
| API key generation | `POST /clients/{id}/api-keys` | 201 + raw key | 201 | Pass | — | Raw key shown once |
| Code execution (Python/JS/C++/Java) | `POST /api/v1/execute` | Accepted + stdout | All Accepted | Pass | Judge0 was stopped; started host compose without changing conf | Java needs valid `Main` class source |
| Async submissions | `POST /submissions` + `GET /submissions/{token}` | 202 then Accepted `42` | Pass | Pass | — | — |
| Package catalogue | Seed + `GET /packages/search?q=*` for 10 pkgs | approved hits | 10/10 approved | Pass | Empty catalogue → ran `scripts/seed_package_catalogue.py` | Versions curated for analysis Python 3.11; not auto-latest |
| Package install job | `POST /projects/2/packages` numpy/pandas | lock + job | 202 succeeded/conflict warnings | Pass | Lockfile only until analysis refresh | Judge0 import still fails (by design) |
| Analysis env refresh | `POST /lsp/projects/2/refresh` | pip into `.analysis-venv` | numpy+pandas installed | Pass | Worker + shared `lsp_workspaces` volume | Does not touch FastAPI venv |
| Package listing | `GET /projects/2/packages` | deps listed | numpy (+pandas before remove) | Pass | — | — |
| Package import (Judge0) | `import numpy` via execute | Documented fail without enhanced runtime | `ModuleNotFoundError` | Pass (expected fail) | Standard Judge0 image has no third-party libs | Requires separate enhanced runtime / isolation review |
| Package-aware IntelliSense | completions/hover on `np.` after refresh | array/zeros/docs | 639 items; hover on `array` | Pass | Prior Pyright wrapper fix in backend image | Completions require analysis refresh after lock |
| Package removal | `DELETE /projects/2/packages/pandas` | 200 deps=1 | 200 after fix | Pass | SQLAlchemy deleted-instance on lock rebuild → expire `dependencies` before rebuild | Analysis env cleared via `analysis_ready=false` |
| IntelliSense completions | math.*, greet, builtins | 200 + real labels | 200 (sqrt/sin/greet) | Pass | Pyright was exiting: Node entry wrappers | Sessions idle-evicted; recreate via ticket |
| Hover / signatures | hover math.sqrt; `POST /intellisense/signature` | docs + params | 200 | Pass | Path is `/signature` not `/signature-help` | — |
| WebSocket LSP | ticket + `ws://…/api/v1/lsp/ws` | open + session notify | WS_OPEN + `$/btccode/session` | Pass | Nginx WS proxy already configured | Ticket TTL 120s |
| Python SDK | `BTCCode.compiler.execute` + packages.search | Accepted + total≥1 | Pass | Pass | — | base_url `http://127.0.0.1:8080` |
| JavaScript SDK | `BTCCode.compiler.execute` | Accepted | Pass | Pass | — | — |
| Embeddable React Editor | dist `BTCCodeEditor.js` present | present | present | Pass | Build artifact check | Full browser embed not re-driven in CI |
| Persistence after restart | restart backend; login; catalogue; project deps | retained | numpy=1, deps=1 | Pass | MySQL staging volume preserved | Did not delete volumes |

## Health endpoints

| Check | Result |
|-------|--------|
| `GET /api/v1/health/live` | `{"status":"live","service":"backend"}` |
| `GET /api/v1/health/ready` | ready; database healthy; **judge0 healthy**; languages_count=47 |
| `GET /api/v1/health` | backend + judge0 healthy |

## Phase 14.1 update (Enhanced Python)

| Check | Result |
|-------|--------|
| `GET /api/v1/runtimes` | Standard + Enhanced available |
| Enhanced NumPy / Pandas / Sklearn | Accepted (`30.0` / `90.0` / `10.0`) |
| Standard Judge0 still works | Accepted |
| Service `btccode-enhanced-python-1` | Healthy; not publicly published |

## Known limitations

1. **Judge0 Standard still has no third-party packages.** Use `runtime_id=python-enhanced` for approved libs. Enhanced is trusted-local/staging only until production isolation review.
2. **Judge0 remains external** on the Windows host; containers must use `host.docker.internal`, never `localhost`.
3. **Untrusted public code execution** is not approved — production compiler isolation review is required before accepting external untrusted workloads.
4. **AWS not deployed**; `.env` files not overwritten; Judge0 `judge0.conf` not modified.
5. Image CVE scanning (Trivy) still deferred.

## Persistence

- Staging MySQL volume `btccode_mysql_staging_data` retains users, catalogue, projects, and API key metadata across backend container restart.
- Host application `.env` / non-staging DBs were not touched.
- Judge0 Postgres volume retained (stack restarted only).
