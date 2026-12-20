# btcCode Studio — Unified Developer API

Public Compiler-as-a-Service and Code Intelligence API for external integrations.

Interactive OpenAPI: `http://127.0.0.1:8000/docs`

## Authentication

External clients authenticate with the `X-API-Key` header:

```http
X-API-Key: btc_live_...
```

Keys are created in the Developer Dashboard (`/dashboard/api-keys`), stored hashed, and support expiration, revocation, and rotation.

Studio IDE routes also accept JWT Bearer tokens. Package, project, and IntelliSense endpoints accept **either** JWT or `X-API-Key`.

**Do not** put long-lived JWT or API keys in WebSocket URLs. Use short-lived tickets:

1. `POST /api/v1/intellisense/ticket` with auth
2. Connect to `WS /api/v1/intellisense/ws?ticket=...`

Judge0 private tokens are never exposed to clients.

## Compiler (`X-API-Key`)

| Method | Path | Notes |
|--------|------|--------|
| GET | `/api/v1/developer/languages` | Supported Judge0 languages (degraded catalog if Judge0 down) |
| GET | `/api/v1/developer/runtimes` | `python-standard` / `python-enhanced` profiles + limits |
| POST | `/api/v1/developer/execute` | Sync execution + quotas (`runtime_id` optional) |
| POST | `/api/v1/developer/submissions` | Async submit (Judge0 path) |
| GET | `/api/v1/developer/submissions/{id}` | Poll by platform UUID (client-scoped) |
| GET | `/api/v1/developer/usage` | Execution + IntelliSense + package quotas |
| GET | `/api/v1/developer/quota` | Alias of usage |

Studio JWT alternatives: `POST /api/v1/execute`, `GET /api/v1/runtimes`, `POST /api/v1/submissions`.

### Execution lifecycle (async)

1. `POST /api/v1/developer/submissions` → `{ id, token }` (HTTP 202)
2. Poll `GET /api/v1/developer/submissions/{id}` until `status_id` ∈ {3,4,5,6,7,8,11,12}
3. Another client's API key receives **404** for the same `id` (ownership isolation)

### Runtime selection

| `runtime_id` | Engine | Languages |
|--------------|--------|-----------|
| omitted / `python-standard` | Judge0 | All catalog languages |
| `python-enhanced` | Enhanced Python executor | Python 70/71 only (NumPy/Pandas/SciPy/sklearn pins) |

## Packages & projects (JWT or `X-API-Key`)

| Method | Path |
|--------|------|
| GET | `/api/v1/packages/search?q=` |
| GET | `/api/v1/packages/{name}` |
| GET | `/api/v1/packages/{name}/versions` |
| POST/GET/PATCH/DELETE | `/api/v1/projects` / `{id}` |
| GET | `/api/v1/projects/{id}/packages` |
| POST | `/api/v1/projects/{id}/packages` |
| DELETE | `/api/v1/projects/{id}/packages/{name}` |
| GET | `/api/v1/package-jobs/{id}` |

Installs update **project lockfiles** and analysis environments. They do **not** pip-install into Judge0 unless an enhanced runtime is enabled.

## IntelliSense (JWT or `X-API-Key`)

| Method | Path |
|--------|------|
| GET | `/api/v1/intellisense/status` |
| POST | `/api/v1/intellisense/ticket` |
| POST | `/api/v1/intellisense/completions` |
| POST | `/api/v1/intellisense/hover` |
| POST | `/api/v1/intellisense/signature` |
| POST | `/api/v1/intellisense/diagnostics` |
| POST | `/api/v1/intellisense/definition` |
| WS | `/api/v1/intellisense/ws?ticket=` |

Results come from Pyright static analysis for the authorized project workspace.

Studio Monaco continues to use `/api/v1/lsp/*` (same ticket/WS bridge).

## Quotas

- **Execution** quotas are separate from **IntelliSense** and **package** ops.
- Autocomplete does not consume compiler execution quota.
- Rate limits are per client feature bucket (in-process; not multi-worker shared yet).

## Error codes

| Code | Meaning |
|------|---------|
| 401 | Missing/invalid/revoked/expired API key or JWT |
| 403 | Inactive client / ownership denied |
| 404 | Project, package, or submission not found |
| 413 | Source too large |
| 429 | Rate limit or quota exceeded |
| 502/503/504 | Language server or Judge0 unavailable |

## SDKs and examples

- Python SDK: `sdks/python` (see `docs/SDK.md`)
- JavaScript SDK: `sdks/javascript`
- Quickstarts: `examples/python/quickstart.py`, `examples/nodejs/quickstart.mjs`
- Server-side fetch: `examples/javascript/server-fetch.mjs`
- curl: `examples/curl/developer_api.sh`
- External web client (key stays on proxy): `examples/external-client/`
- Postman: `docs/postman/btccode-developer-api.postman_collection.json`

## Automated smoke

```bash
# Unit / integration (TestClient; mocked dispatch)
pytest tests/test_platform_api_keys.py tests/test_platform_developer.py -q

# Live staging (creates ephemeral user + API key; paces executions)
set BTCCODE_API_BASE=http://127.0.0.1:8080
python scripts/developer_api_smoke.py --base http://127.0.0.1:8080 --pace 6.5
```

Reports: `reports/phase15_20_developer_api_smoke_latest.{json,md}`

## Security limitations

- Local Judge0 image is for trusted testing only — production security review required before public exposure.
- Language analysis never executes user code; package installs for IntelliSense stay in isolated analysis venvs.
- Rate limiter is process-local (not multi-worker shared yet).
- Per-key fine-grained permission scopes are not implemented; keys inherit the owning client quotas.
- Definition navigation is restricted to the owned project workspace.
- No Docker daemon or host filesystem access is exposed to API clients.
- Never place `BTCCODE_API_KEY` in browser bundles; use a server-side proxy.
