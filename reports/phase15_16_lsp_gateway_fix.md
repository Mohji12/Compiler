# Phase 15.16 — LSP Gateway Completion Hang Fix

## Exact root cause (confirmed)

**Faulty file / lines (pre-fix):** `app/api/v1/lsp.py` initialize rewrite (~319–338)

The gateway **forced** these onto every client `initialize`:

```python
params["workspaceFolders"] = [{"uri": root_uri, "name": f"project-{…}"}]
workspace_caps["configuration"] = True   # injected when missing
workspace_caps.setdefault("workspaceFolders", True)
```

The frontend also advertised `workspace.workspaceFolders: true` and sent a `workspaceFolders` array (`frontend/src/services/lspClient.js`).

### Diagnostic proof (local, same `pyright-langserver --stdio`)

| Initialize shape | After `didOpen` | `textDocument/completion` |
|------------------|-----------------|---------------------------|
| Minimal (`rootUri` + textDocument completion caps) | diagnostics / log messages | **84 items**, `sqrt`/`sin`/`cos` |
| `workspace.workspaceFolders: true` (+ folders array) | **no messages** | **TIMEOUT** |
| `workspace.configuration: true` only | config requests answered | **84 items OK** |
| Both folders + configuration (old gateway shape) | **no messages** | **TIMEOUT** |

Scripts: `scripts/_probe_gateway_protocol.py`, `scripts/_probe_init_bisect.py`.

So: initialize still succeeded, stdin writes for `didOpen` / `completion` completed (`write-ok` logs), but Pyright never emitted further stdout — matching EC2 `lsp_gateway dir=client->pyright method=textDocument/completion` with no `pyright->client` reply.

### Earlier contributing fixes (still required)

1. **Stdout pump must not await stdin drain / WS send** — stdin writer queue + outbound queue (`app/api/v1/lsp.py`).
2. **Do not put empty `.analysis-venv` in `extraPaths` / omit `venv` keys** — `app/services/lsp_service.py`.
3. **Gateway auto-acks** `workspace/configuration`, `workspace/workspaceFolders`, etc.

Those alone were insufficient while `workspaceFolders` remained advertised.

## Fix applied

1. **Gateway** (`app/api/v1/lsp.py`): on `initialize`, set `rootUri`, strip `rootPath` / `workspaceFolders`, and **remove** `capabilities.workspace.workspaceFolders`. Do not force `configuration: true`.
2. **Frontend** (`frontend/src/services/lspClient.js`): send minimal initialize (no workspaceFolders capability / array).
3. **Tests** (`tests/test_lsp_websocket_completion.py`): Test B uses the same minimal initialize.

## Modified files

- `app/api/v1/lsp.py` — strip `workspaceFolders` from initialize (fault fix)
- `frontend/src/services/lspClient.js` — align client initialize
- `tests/test_lsp_websocket_completion.py` — live uvicorn WS test uses minimal init
- `app/services/lsp_service.py` — prior: no `venv` keys; skip empty overlay paths
- `app/services/intellisense_service.py` — prior: server-request acks in REST RPC
- `reports/phase15_16_lsp_gateway_fix.md` — this report

## Mandatory test results (local, real Pyright — not mocked)

```
tests/test_lsp_websocket_completion.py::test_a_direct_pyright_math_completion PASSED
tests/test_lsp_websocket_completion.py::test_b_fastapi_websocket_math_completion PASSED
tests/test_lsp_completion_gateway.py::… 3 PASSED
======================== 5 passed in 39.48s ========================
```

- **Test A:** direct stdio → real `math.` suggestions (`sqrt`/`sin`/`cos`).
- **Test B:** authenticated FastAPI WebSocket (live uvicorn) → matching completion response id + real `math.` suggestions.

NumPy / Pandas: shared `ANALYSIS_SITE_PACKAGES` is empty on this Windows host (`shared_site_package_paths() == []`). Verify on EC2 where `/opt/analysis-runtime/.../site-packages` is present (`np.` / `pd.`).

## EC2 deployment (Judge0 stays stopped)

```bash
cd /opt/btccode/compiler-backend
git pull

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  build backend frontend package-worker

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  up -d backend package-worker frontend proxy

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/refresh_analysis_workspaces.py
```

In-container A/B (optional):

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend pytest tests/test_lsp_websocket_completion.py -v --tb=short
```

Watch gateway:

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  logs -f backend | grep lsp_gateway
```

Expect `client->pyright … textDocument/completion id=N` then `pyright->client … items=… duration_ms=…` and `gateway->browser(send-ok)`.

## Browser acceptance (post-deploy)

- `math.` → `sqrt`, `sin`, `cos` (no timeout; response id matches)
- `np.` / `pd.` → real NumPy / Pandas suggestions
- Hover + signature help work
- Enhanced Python execution still works

## Security / non-goals preserved

- Auth ticket + tenant workspace isolation unchanged
- No Judge0 / credential / DB volume changes
- No Pyright reinstall; no timeout increase as the “fix”
- No fake Monaco suggestions
