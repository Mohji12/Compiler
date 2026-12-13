# Phase 15.16 — Empty Pyright Completion Results Fix

## EC2 evidence (post gateway hang fix)

- WebSocket / stdin / matching JSON-RPC id all worked
- Log: `id=3 result=True error=False items=0 duration_ms=2`
- Monaco: **No suggestions** (not Loading)
- NumPy: red underline (missing import)

`duration_ms=2` with `items=0` means Pyright answered immediately with an empty list — not a hang.

## Exact root cause

### 1. Monaco ↔ Pyright document race (primary — empty `math.` completions)

Completion was triggered on `.` from the **live Monaco model position**, while `textDocument/didChange` was sent from the **debounced React `value`** (~250ms later).

Sequence on EC2:

1. LSP buffer still had text without the trailing `.`
2. Completion position was already after `.`
3. Pyright returned **`items=[]` in ~2ms**

Fault locations:

- `frontend/src/hooks/usePyrightIntelliSense.js` — completion used Monaco position; sync used delayed React `value`
- `frontend/src/services/lspClient.js` — no flush-before-completion / incomplete retry

### 2. `workspace/configuration` returning `null` (secondary — can wipe analysis settings)

Gateway / client answered `workspace/configuration` with `[null, …]`. That can clear `python.analysis` overrides and interfere with file-based `extraPaths` / interpreter resolution (NumPy/Pandas missing-import diagnostics).

Fault: `app/api/v1/lsp.py` `_gateway_handle_server_request` (and matching frontend / REST RPC replies).

### 3. NumPy/Pandas unresolved imports

When shared analysis site-packages are present, `pyrightconfig.json` must keep top-level:

`/opt/analysis-runtime/lib/python3.11/site-packages`

Session start now logs `extraPaths` / `pythonVersion` for verification. Missing shared root logs a warning for Enhanced (3.11).

## Fix summary

1. **Flush Monaco `model.getValue()` via `syncDocument` before completion / hover / signature**
2. **Shorter Monaco `onDidChangeContent` sync (120ms)** in addition to React value
3. **Retry once** when Pyright returns `isIncomplete` + empty items
4. **`workspace/configuration` → `[{}, …]`**; strip `configuration` / `workspaceFolders` capabilities on initialize
5. **WS regression tests**: didChange-flush race + numpy/pandas against fake `ANALYSIS_SITE_PACKAGES`

## Modified files

- `frontend/src/hooks/usePyrightIntelliSense.js`
- `frontend/src/services/lspClient.js`
- `app/api/v1/lsp.py`
- `app/services/lsp_service.py`
- `app/services/intellisense_service.py`
- `tests/test_lsp_websocket_completion.py`
- `reports/phase15_16_empty_completion_fix.md`

## Tests

```text
tests/test_lsp_websocket_completion.py::test_a_direct_pyright_math_completion
tests/test_lsp_websocket_completion.py::test_b_fastapi_websocket_math_completion
tests/test_lsp_websocket_completion.py::test_b_websocket_completion_after_didchange_flush
tests/test_lsp_websocket_completion.py::test_b_websocket_numpy_pandas_completions
```

Expect real labels: `sqrt`/`sin`/`cos`, `mean`/`array`, `DataFrame`/`read_csv` (no hardcoded suggestions).

## EC2 deploy

```bash
cd /opt/btccode/compiler-backend
git pull

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  build backend frontend

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  up -d backend frontend proxy

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/refresh_analysis_workspaces.py

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend pytest tests/test_lsp_websocket_completion.py -v --tb=short
```

Verify config:

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec backend sh -c 'python -c "import json,glob; p=glob.glob(\"/app/data/lsp-workspaces/user_*/project_*/pyrightconfig.json\")[0]; print(p); print(json.load(open(p)))"'
```

Expect `"pythonVersion": "3.11"` and top-level `extraPaths` containing `/opt/analysis-runtime/lib/python3.11/site-packages`.

## Browser acceptance

- `math.` → `sqrt`, `sin`, `cos` (no empty flash / no timeout)
- `np.` → `mean`, `array`, …
- `pd.` → `DataFrame`, `read_csv`, …
- Matching completion response ids; hover + signature help work
- No NumPy/Pandas missing-import errors when analysis runtime is mounted
