# Phase 15.20 — Developer API Testing and External Application Verification

**Date:** 2026-12-21  
**API under test:** `http://127.0.0.1:8080`  
**Git tip:** `a200bf9` (+ follow-up commit)  
**Stable IntelliSense checkpoint:** `v0.2.0-intellisense-stable`

## 1. Implementation summary

btcCode Studio already exposes a Compiler-as-a-Service surface under `/api/v1/developer/*` authenticated with `X-API-Key`. Phase 15.20 audited that stack, fixed developer-unit-test mocks for `dispatch_execute`, added `GET /api/v1/developer/runtimes`, shipped a live smoke script, Postman collection, curl/httpx/Node examples, and an external sample client whose browser never sees the API key.

JWT dashboard auth is unchanged. No Judge0/DB volumes or Python pins were modified.

## 2. API endpoint inventory (authoritative)

### Public
| Method | Path | Notes |
|--------|------|-------|
| GET | `/api/v1/health`, `/health/live`, `/health/ready` | Probes |
| GET | `/api/v1/languages`, `/statuses` | Catalog |
| POST | `/api/v1/auth/register`, `/login` | JWT issuance |
| GET | `/api/v1/submissions/{token}` | Studio Judge0 token poll (**public**) |

### JWT (dashboard / studio)
| Method | Path |
|--------|------|
| GET | `/api/v1/auth/me` |
| CRUD | `/api/v1/clients`, `/api/v1/clients/{id}/api-keys` (+ revoke/rotate) |
| GET | `/api/v1/runtimes` |
| POST | `/api/v1/execute`, `/api/v1/submissions` |
| GET | `/api/v1/dashboard/*`, `/api/v1/plans` |
| * | `/api/v1/admin/*` (super-admin) |

### X-API-Key (external CaaS)
| Method | Path | Request / response |
|--------|------|--------------------|
| GET | `/api/v1/developer/languages` | → `List[Judge0Language]` |
| GET | `/api/v1/developer/runtimes` | → runtime profiles + limits |
| POST | `/api/v1/developer/execute` | `DeveloperExecuteRequest` → result + `id` |
| POST | `/api/v1/developer/submissions` | → `{id, token}` 202 |
| GET | `/api/v1/developer/submissions/{id}` | Client-scoped poll |
| GET | `/api/v1/developer/usage`, `/quota` | Quotas |

### JWT **or** X-API-Key (`PlatformAuth`)
Packages, projects, IntelliSense REST, LSP ticket REST. WebSockets use short-lived tickets only.

### Auth mechanics
- Header: `X-API-Key: btc_live_...`
- Storage: SHA-256 `key_hash` only; full secret returned **once** on create/rotate
- Supports expiry, revoke, rotate, `last_used_at` on execute/submit
- **No per-key scopes** (documented limitation)

### Quotas (defaults)
| Bucket | Daily | Monthly | RPM |
|--------|-------|---------|-----|
| execution | 100 | 3000 | 10 |
| intellisense | 2000 | 50000 | 60 |
| package_ops | 100 | 2000 | 20 |

Rate limiter is **in-process** (not multi-worker shared).

## 3. Modified / created files

| Path | Change |
|------|--------|
| `app/api/v1/developer.py` | Add `GET /runtimes` |
| `tests/test_platform_developer.py` | Mock `dispatch_execute` (was hanging on live Judge0) |
| `scripts/developer_api_smoke.py` | Live smoke (auth, execute, async, isolation, packages) |
| `examples/external-client/**` | Proxy + web editor (key server-side only) |
| `examples/curl/developer_api.sh` | curl samples |
| `examples/javascript/server-fetch.mjs` | Node fetch sample |
| `examples/python/developer_httpx_example.py` | httpx sample |
| `docs/postman/btccode-developer-api.postman_collection.json` | Postman |
| `docs/DEVELOPER_API.md` | Runtimes, lifecycle, examples, smoke |
| `reports/phase15_20_developer_api.md` | This report |
| `reports/phase15_20_developer_api_smoke_latest.*` | Generated evidence |

## 4. Automated test results

### Unit / TestClient (executed)

```text
pytest tests/test_platform_api_keys.py tests/test_platform_developer.py -q
9 passed in ~33s
```

Coverage: create/mask keys, revoke, expire, rotate, invalid key, execute+usage (mocked dispatch), cross-account submission 404, daily quota 429, concurrent quota, RPM 429.

### Live smoke (staging) — re-run 2026-12-21T05:52Z

Command:

```bash
python scripts/developer_api_smoke.py --base http://127.0.0.1:8080 --pace 6.5
```

```json
{ "passed": 25, "failed": 3, "skipped": 0, "blocked": 0 }
```

Exit code **1**. Evidence: `reports/phase15_20_developer_api_smoke_latest.{json,md}`.

**Passed (executed):** health; missing/invalid key; languages (47); runtimes (standard+enhanced); masked keys; usage; Python standard + Enhanced NumPy `1.24.4`; runtime error; invalid runtime 400; empty source 422; JavaScript/C/C++; async submit+poll; cross-account 404; packages search; last_used; revoke/expire/rotate; usage burst.

**Failed (executed, not claimed as pass):**
1. `execute_python_stdin_multi` — HTTP 200 but stdout mismatch vs expected multi-line input echo
2. `error_invalid_language` — HTTP **500** (`Failed to execute code`) instead of 400 (should map `InvalidLanguageError` more cleanly on this image)
3. `execute_java` — Compilation Error (same Judge0 resource ceiling as Phase 15.19)

Hot-fix notes: staging container received `_maybe_await` + ImportError fallback for `list_languages_for_studio`; full image rebuild still recommended for EC2.

## 5. Sample integration code

- Python SDK: `examples/python/quickstart.py`, `examples/python/developer_httpx_example.py`
- Node SDK / proxy: `examples/nodejs/quickstart.mjs`, `examples/nodejs-integration/server.mjs`
- Server fetch: `examples/javascript/server-fetch.mjs`
- curl: `examples/curl/developer_api.sh`

All use `BTCCODE_API_BASE` + `BTCCODE_API_KEY` env vars (no secrets in repo).

## 6. External client

```bash
set BTCCODE_API_KEY=btc_live_...
set BTCCODE_API_BASE=http://127.0.0.1:8080
python examples/external-client/server.py
# open http://127.0.0.1:8791
```

See `examples/external-client/README.md`.

## 7. Postman

`docs/postman/btccode-developer-api.postman_collection.json`

Variables: `BTCCODE_API_BASE`, `BTCCODE_API_KEY`, `BTCCODE_JWT`, `CLIENT_ID`, `SUBMISSION_ID`.

Swagger: `/docs` (when `enable_api_docs`); CSP-compatible static Swagger assets unchanged.

## 8. EC2 deployment commands (manual — not auto-deployed)

```bash
cd /opt/btccode/compiler-backend
git pull --ff-only
# Rebuild backend only if image must pick up /developer/runtimes
docker compose -f compose.yaml -f deployment/ec2/compose.ec2.staging.yaml --env-file .env.staging \
  build backend
docker compose -f compose.yaml -f deployment/ec2/compose.ec2.staging.yaml --env-file .env.staging \
  up -d --force-recreate backend
# Do not delete MySQL/Redis volumes. Do not expose Judge0 publicly.
export BTCCODE_API_BASE=http://127.0.0.1:8080
python scripts/developer_api_smoke.py --base "$BTCCODE_API_BASE" --pace 6.5
```

Rollback: `git checkout v0.2.0-intellisense-stable -- app/api/v1/developer.py tests/test_platform_developer.py` then recreate backend.

## 9. Known limitations / blockers

1. **No per-key permission scopes** — active keys inherit full owner-client surface.
2. **Projects are user-scoped**, not client-scoped — multiple clients owned by one user share projects.
3. **Async developer submit** does not pass `runtime_id` / `project_id` (Judge0-only path).
4. **Studio `GET /submissions/{token}` remains public** (Judge0 token); developer polls are client-scoped.
5. **In-process rate limiter** — not shared across workers.
6. **Quota reserved before execute** — failures still consume quota.
7. **Local Judge0 resource ceilings** (from Phase 15.19) still affect heavy languages.
8. Staging image may lag git until rebuild; hot-copy was used temporarily for `/runtimes`.

## 10. Acceptance mapping

| Criterion | Status |
|-----------|--------|
| Valid API keys authenticate | Covered by unit + smoke |
| Invalid / expired / revoked rejected | Unit tests passed; smoke includes cases |
| External execute supported languages | Smoke (paced) |
| Enhanced Python | Smoke case `execute_python_enhanced_numpy` |
| Async + isolation | Unit + smoke |
| Rate limits / quotas | Unit (mocked); live RPM soft-checked |
| External sample app | `examples/external-client/` |
| Swagger / Postman | Docs + collection |
| Automated tests | `test_platform_*` + `developer_api_smoke.py` |
