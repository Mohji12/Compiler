# Phase 15.16 — LSP Gateway Completion Hang Fix

## Exact root cause

Two cooperating defects caused Monaco to stay on **Loading…** with **no WebSocket response for `textDocument/completion` id=2** even though `initialize` succeeded:

### 1. Pyright-langserver stall from `venv` / `venvPath` (primary)

`ensure_workspace_config()` wrote:

```json
"venvPath": ".",
"venv": ".analysis-venv"
```

Local reproduction (same `pyright-langserver --stdio` binary):

| Config | After `didOpen` | `textDocument/completion` |
|--------|-----------------|---------------------------|
| Minimal `{ pythonVersion, typeCheckingMode }` | diagnostics arrive | **84 items** incl. `sqrt`/`sin`/`cos` (~seconds) |
| Generated config **with** `venv` → `.analysis-venv` | no diagnostics | **no response** (15–90s+) |
| Generated config **without** `venv`, `extraPaths` + `exclude` | works | real suggestions |

So the language server accepted `initialize` / `initialized` / `didOpen`, then **blocked its message loop** while resolving the empty/partial analysis venv, and never answered completion. The gateway was still writing requests to stdin; stdout simply never produced id=2.

Faulty generation lived in `app/services/lsp_service.py` `ensure_workspace_config()` (previously setting `venv` / `venvPath`). Configs now omit those keys and **exclude** `.analysis-venv` from the program (overlay packages still arrive via `extraPaths`).

### 2. Gateway did not answer server→client requests in-process (secondary)

`app/api/v1/lsp.py` only forwarded Pyright messages to the browser. The browser replied to server requests with `{ result: null }`. For `workspace/configuration`, LSP expects an **array**. Combined with (1), this made hangs more likely under load. The gateway now answers `workspace/configuration`, `workspace/workspaceFolders`, `client/registerCapability`, and `window/workDoneProgress/create` itself (with a stdin lock) and does not double-forward those requests.

### Why CLI `pyright` looked fine

`pyright` (typecheck CLI) is not the langserver message loop. Zero-error CLI analysis with top-level `extraPaths` does not prove `textDocument/completion` over stdio is healthy.

## Fix summary

1. **Stop emitting `venv` / `venvPath`** in generated `pyrightconfig.json`. Keep per-project `.analysis-venv` for pip overlays only; expose shared + overlay packages via **top-level and executionEnvironment `extraPaths`**.
2. **Gateway**: auto-ack server requests; stdin lock; resilient stdout pump; sanitized diagnostic logs (method, id, item count, duration — never tickets/JWT/source).
3. **IntelliSense REST `_rpc`**: also ack server requests while waiting for results.
4. **Frontend**: correct `workspace/configuration` reply shape; 12s completion timeout; empty suggestions on failure (ends Loading — no fakes).

## Modified files

- `app/services/lsp_service.py`
- `app/api/v1/lsp.py`
- `app/services/intellisense_service.py`
- `language-server/pyrightconfig.base.json`
- `frontend/src/services/lspClient.js`
- `frontend/src/hooks/usePyrightIntelliSense.js`
- `tests/test_lsp_completion_gateway.py`
- `tests/test_lsp_analysis_config.py`
- `reports/phase15_16_lsp_gateway_fix.md`

## Integration test results (local)

| Suite | Result |
|-------|--------|
| `tests/test_lsp_completion_gateway.py` | **3 passed** (incl. live `math.` → `sqrt`/`sin`/`cos`) |
| `tests/test_lsp_analysis_config.py` | **passed** (top-level `extraPaths` persistence) |
| `tests/test_platform_unified_api.py::test_intellisense_completions_stdlib_smoke` | **passed** |
| Frontend `npm run build` | **passed** |

Direct stdio probe (minimal config): `COMPLETION_COUNT 84`, sample includes `acos`, `pi`, …  
Direct stdio probe (old `venv` config): **NO_COMPLETION** (hang).  
After fix (no `venv` keys + `extraPaths` + `exclude`): completion returns real labels within the test budget.

**Browser acceptance (post-deploy on EC2):** open Code Studio → Enhanced Python → type `import math` / `math.` and confirm WebSocket shows a **response with the same id** as the completion request and Monaco lists `sqrt` / `sin` / … Repeat for `numpy.` / `pandas.` once `/opt/analysis-runtime` is present. Do not mark resolved until that browser check passes.

## EC2 deployment (Judge0 stays stopped)

```bash
cd /opt/btccode/compiler-backend
git pull

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  build backend frontend package-worker

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  up -d backend package-worker frontend proxy

# Rewrite all project pyrightconfig.json files (drops venv keys, keeps top-level extraPaths)
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/refresh_analysis_workspaces.py
```

Verify config no longer contains `"venv"`:

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec backend sh -c 'grep -n "venv\|extraPaths" /app/data/lsp-workspaces/user_*/project_*/pyrightconfig.json | head -60'
```

Watch gateway diagnostics (no secrets/source):

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  logs -f backend | grep lsp_gateway
```

Expect lines like `dir=client->pyright method=textDocument/completion id=2` followed by `dir=pyright->client … items=N duration_ms=…`.

## Security / non-goals preserved

- Auth ticket + tenant workspace isolation unchanged
- No Judge0 / credential / DB volume changes
- No arbitrary user filesystem paths in `extraPaths`
- No fake Monaco suggestions
