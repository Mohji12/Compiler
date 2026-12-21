# btcCode Studio SDK Documentation

Version: **0.2.0** (local packages only — not on PyPI/npm)

Phase 15.21 report: `reports/phase15_21_sdk_integration.md`  
Publishing: `docs/SDK_PUBLISHING.md`  
Artifacts: `reports/artifacts/`

## Architecture

| Layer | Python | JavaScript / TypeScript |
|-------|--------|-------------------------|
| Client | `BTCCode` / `AsyncBTCCode` | `BTCCodeClient` |
| Auth | `X-API-Key` via env / ctor | `apiKey` or `getHeaders` proxy |
| Compiler | `compiler` / `run()` | `compiler` / `run()` |
| Languages | `languages()` | `languages()` |
| Runtimes | `runtimes()` | `runtimes()` |
| Packages | `packages` | `packages` |
| Projects | `projects` | `projects` |
| Usage | `usage()` / `quota()` | `usage()` / `quota()` |
| Health | `health()` | `health()` |
| Errors | `btccode.errors` | `@btccode/sdk` error classes |

## Implemented developer APIs

### Compiler (`X-API-Key`)
- `GET /api/v1/developer/languages`
- `GET /api/v1/developer/runtimes`
- `POST /api/v1/developer/execute`
- `POST /api/v1/developer/submissions`
- `GET /api/v1/developer/submissions/{id}`
- `GET /api/v1/developer/usage` / `quota`
- `GET /api/v1/health`

### Packages & projects (JWT or `X-API-Key`)
- Search, versions, install jobs, project CRUD

### IntelliSense (JWT or `X-API-Key`)
- REST helpers + ticket-based WebSocket

**Not supported:** canceling in-flight submissions (API has no cancel endpoint). SDK raises `UnsupportedOperationError`.

## Packages

| Name | Path | Install |
|------|------|---------|
| `btccode` (proposed PyPI: `btccode-sdk`) | `sdks/python` | `pip install -e sdks/python` |
| `@btccode/sdk` | `sdks/javascript` | `cd sdks/javascript && npm i && npm run build` |
| `@btccode/react` | `sdks/react` | build `@btccode/sdk` first |

**Not published.** Do not document public registry installs until ownership is verified.

## Method reference (common)

| Intent | Python | JS/TS |
|--------|--------|-------|
| List languages | `client.languages()` | `client.languages()` |
| List runtimes | `client.runtimes()` | `client.runtimes()` |
| Sync execute | `client.execute(...)` / `client.run(...)` | `client.execute(...)` / `client.run(...)` |
| Async submit | `client.submit(...)` | `client.submit(...)` |
| Poll result | `client.get_submission(id)` | `client.getSubmission(id)` |
| Wait | `client.wait_for_submission(id)` | `client.waitForSubmission(id)` |
| Cancel | raises `UnsupportedOperationError` | raises `UnsupportedOperationError` |
| Usage / quota | `client.usage()` / `client.quota()` | `client.usage()` / `client.quota()` |
| Health | `client.health()` | `client.health()` |
| Packages | `client.search_packages` / `install_package` | `searchPackages` / `installPackage` |

`run()` uses synchronous `/execute` by default (one charge). Pass `wait=False` to create a submission instead.

## Authentication

- Server SDKs: `BTCCODE_API_KEY` + optional `BTCCODE_BASE_URL` / `BTCCODE_TIMEOUT`
- Production: `BTCCODE_BASE_URL=https://compiler.xzintix.com` (or your domain) — always HTTPS
- Browser embeds: backend proxy + short-lived session headers
- Never put permanent API keys in frontend bundles or WebSocket URLs
- TLS verification is **on** by default (`verify=True`)

## Error model

| Condition | Exception |
|-----------|-----------|
| Invalid key | `UnauthorizedError` |
| Expired key | `ExpiredKeyError` |
| Revoked key | `RevokedKeyError` |
| Permission / tenant | `ForbiddenError` |
| Rate limit | `RateLimitError` (+ `retry_after`) |
| Quota | `QuotaExhaustedError` |
| Engine down | `CompilerUnavailableError` (503) |
| Validation | `ValidationError` |

Compiler **Accepted / Compilation Error / Runtime Error** results are normal `ExecuteResult` payloads — not exceptions.

## Retries

- Retries apply to **idempotent GET/HEAD** only (network errors, 5xx, 429 with Retry-After)
- Exponential backoff + jitter
- **POST execute/submit are never auto-retried** (prevents duplicate charges)

## Examples

- `examples/python/quickstart.py`
- `examples/nodejs/quickstart.mjs`
- `examples/integrations/` (FastAPI, Flask, Express, React-via-backend, LMS, assessment)
- `examples/react-embed/`

## Local commands

```bash
# Python
pip install -e "sdks/python[dev]"
pytest sdks/python/tests -q
python -m build --outdir reports/artifacts -C sdks/python
# or: cd sdks/python && python -m build

# JavaScript
cd sdks/javascript && npm install && npm run build && npm test && npm pack

# Staging smoke (live)
set BTCCODE_API_KEY=...
set BTCCODE_BASE_URL=https://your-ec2-host
python scripts/sdk_staging_smoke.py
```

## EC2 staging verification

```bash
export BTCCODE_BASE_URL="https://<staging-host>"
export BTCCODE_API_KEY="<server-side-key>"
python scripts/sdk_staging_smoke.py
bash deployment/ec2/check-judge0.sh   # on the instance
```

If Judge0 is down on EC2, multi-language / standard Python via SDK will fail with `CompilerUnavailableError` while Enhanced Python may still succeed — treat that as a staging blocker (see Phase 15.20 / Judge0 docs).

## CI

`.github/workflows/sdk-ci.yml` — lint/build/mocked tests/artifact pack. Manual workflow_dispatch for staging smoke. **No auto-publish.**
