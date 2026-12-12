# btcCode Studio SDK Documentation

Version: **0.1.0** (local packages only — not on PyPI/npm)

Phase 12 reports: `reports/api_compatibility_phase12.md`, `reports/phase12_completion_report.md`  
Artifacts: `reports/artifacts/` (`btccode` wheel/sdist, `@btccode/sdk` / `@btccode/react` tarballs)

## Implemented developer APIs (verified via OpenAPI)

### Compiler (`X-API-Key`)
- `GET /api/v1/developer/languages`
- `POST /api/v1/developer/execute`
- `POST /api/v1/developer/submissions`
- `GET /api/v1/developer/submissions/{id}`
- `GET /api/v1/developer/usage` / `quota`

### Packages & projects (JWT or `X-API-Key`)
- `GET /api/v1/packages/search`, `/{name}`, `/{name}/versions`
- `POST/GET/PATCH/DELETE /api/v1/projects`
- `GET/POST /api/v1/projects/{id}/packages`, `DELETE .../packages/{name}`
- `GET /api/v1/package-jobs/{id}`

### IntelliSense (JWT or `X-API-Key`)
- REST: completions, hover, signature, diagnostics, definition, status, ticket
- WS: `/api/v1/intellisense/ws?ticket=`

## Packages

| Name | Path | Install |
|------|------|---------|
| `btccode` | `sdks/python` | `pip install -e sdks/python` |
| `@btccode/sdk` | `sdks/javascript` | `cd sdks/javascript && npm i && npm run build` |
| `@btccode/react` | `sdks/react` | build `@btccode/sdk` first, then `npm i && npm run build` |

**Not published.** Do not document public `pip install btccode` / `npm i @btccode/sdk` until ownership is verified and packages are released.

## Authentication

- Server SDKs: `BTCCODE_API_KEY` + optional `BTCCODE_BASE_URL`
- Browser embeds: backend proxy + short-lived session headers via `getAuthHeaders` / `getHeaders`
- Never put permanent API keys in frontend bundles or WebSocket URLs

## Error model

SDK exceptions map HTTP failures. Compiler **Accepted/Compilation Error/Runtime Error** results are normal `ExecuteResult` payloads — not exceptions.

## Missing / unsupported

- Public registry publication
- Enhanced Judge0 runtime with third-party imports
- Per-key permission scopes
- Distributed (multi-worker) rate limiting
- Browser WebSocket IntelliSense without a ticket-issuing proxy
- Hardcoded completion catalogs (intentionally absent)

## Examples

- `examples/python/quickstart.py`
- `examples/nodejs/quickstart.mjs`
- `examples/react-embed/`

## Local commands

```bash
# Python
pip install -e "sdks/python[dev]"
pytest sdks/python/tests -q

# JavaScript
cd sdks/javascript && npm install && npm run build && npm test

# React editor
cd sdks/javascript && npm run build
cd ../react && npm install && npm run build
```

## New / modified paths (this deliverable)

**New:** `sdks/**`, `examples/**`, `docs/SDK.md`, `frontend/src/pages/developer/Sdks.jsx`, `sdk/README.md` (pointer)

**Modified:** `frontend/src/routes/AppRoutes.jsx`, `frontend/src/components/dashboard/Sidebar.jsx`, `frontend/src/layouts/DeveloperLayout.jsx`, `README.md`
