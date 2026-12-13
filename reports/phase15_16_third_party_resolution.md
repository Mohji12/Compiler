# Phase 15.16 — Third-party Pyright resolution

## EC2 evidence

- Gateway write/forward OK; matching completion ids
- `items=0 duration_ms=1` for `np.` / `pd.` while `math.` works
- `/opt/analysis-runtime` imports NumPy 1.24.4, Pandas 2.0.3, SciPy 1.10.1, sklearn 1.3.2

`duration_ms=1` + empty items means Pyright treated the prefix as an **unknown name** (import not resolved), not a hang.

## Exact root cause

1. **Wrong interpreter on PATH.** Pyright is spawned from the FastAPI image whose `PATH` starts with `/opt/venv/bin` (no numpy/pandas). Pyright discovers `python` from PATH, so third-party packages are invisible unless `extraPaths` survive.

2. **`workspace/configuration` replies wiped search paths.** The gateway answered every configuration item with `{}` / `null`. Pyright applies those client settings **over** `pyrightconfig.json`, so `python.analysis.extraPaths` became empty even when the file listed `/opt/analysis-runtime/lib/python3.11/site-packages`.

3. **pandas-stubs pin.** `pandas-stubs==2.0.3.230814` is incompatible with numpy 1.24.4 / pandas 2.0.3 when resolved together. Stubs must install in the same pip transaction as runtime pins, then `pip check` + import validation.

## Fix

- Start Pyright with analysis-runtime `bin` prepended to `PATH`; set `initializationOptions.pythonPath` + `extraPaths`.
- Answer `workspace/configuration` with the real extraPaths / interpreter (never null/empty analysis extraPaths).
- Dockerfile: single `pip install -r runtime -r stubs`, drop pandas-stubs, `pip check`, import pins.
- Tests: authenticated WS completions for numpy (`array`/`mean`/`zeros`), pandas (`DataFrame`/`read_csv`), sklearn (`LinearRegression`).

## Modified files

- `app/services/lsp_service.py`
- `app/api/v1/lsp.py`
- `app/services/intellisense_service.py`
- `frontend/src/services/lspClient.js`
- `Dockerfile`
- `Dockerfile.package-worker`
- `language-server/requirements-analysis-stubs.txt`
- `tests/test_lsp_websocket_completion.py`
- `tests/test_lsp_analysis_config.py`
- `tests/test_lsp_completion_gateway.py`
- `reports/phase15_16_third_party_resolution.md`

Gateway stdin/stdout pumps were **not** rewritten.

## Tests

```text
pytest tests/test_lsp_websocket_completion.py tests/test_lsp_analysis_config.py tests/test_lsp_completion_gateway.py -v
```

## EC2 deploy (Judge0 stays stopped; no DB volume changes)

```bash
cd /opt/btccode/compiler-backend
git pull

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  build backend package-worker frontend

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  up -d backend package-worker frontend proxy

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/refresh_analysis_workspaces.py

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend pytest tests/test_lsp_websocket_completion.py tests/test_lsp_analysis_config.py -v --tb=short
```

Verify config + interpreter:

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec backend sh -c 'python -c "import json,glob; p=glob.glob(\"/app/data/lsp-workspaces/user_*/project_*/pyrightconfig.json\")[0]; print(json.load(open(p)))"'

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec backend /opt/analysis-runtime/bin/python -c "import numpy,pandas,sklearn; print(numpy.__version__, pandas.__version__, sklearn.__version__)"
```

Expect top-level `extraPaths` to include `/opt/analysis-runtime/lib/python3.11/site-packages`.
Logs should show `items>0` for numpy/pandas completions, not `items=0 duration_ms=1`.
