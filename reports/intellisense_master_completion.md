# IntelliSense master completion (Phases 3–10)

Phases 1–2 landed earlier (`reports/intellisense_architecture_audit.md`, `reports/phase2_runtime_registry.md`). This document covers 3–10.

## Exact issues addressed

| Phase | Issue | Resolution |
|-------|--------|------------|
| 3 | No module owned extraPaths, interpreter, health | `app/runtime/environment_manager.py` |
| 4 | pyrightconfig could omit canonical `/opt/analysis-runtime/...` | `write_pyright_config` always publishes registry extraPaths for Enhanced |
| 5 | Pins could drift vs stubs | `dependency_sync.validate_dependency_alignment`; pandas-stubs pin blocked |
| 6 | Catalogue vs analysis vs execution mixed | `package_status` + search fields; baked numpy is analysis-ready without overlay pip |
| 7 | Stale completions / silent WS drop | completion sequence ignore; one reconnect; no Pyright restart on keystroke |
| 8 | JWT 401 left LSP socket live | `btccode:unauthorized` disposes session; WS 4401 → unauthorized |
| 9 | Missing definition / auto-import edits | Monaco definition provider + `additionalTextEdits` from Pyright |
| 10 | Need real (not mocked) tests | registry, env manager, dep sync, existing WS math/numpy tests |

Gateway stdin/stdout pumps were **not** rewritten.

## Files modified / added

- `app/runtime/environment_manager.py`
- `app/runtime/dependency_sync.py`
- `app/services/lsp_service.py`
- `app/services/package_service.py`
- `app/schemas/packages.py`, `app/schemas/lsp.py`
- `frontend/src/services/lspClient.js`
- `frontend/src/hooks/usePyrightIntelliSense.js`
- `tests/test_environment_manager.py`
- `scripts/diagnose_intellisense.py`
- `reports/intellisense_master_completion.md`

## Automated tests

Local (real Pyright, not mocked):

```
tests/test_environment_manager.py — 6 passed
tests/test_runtime_registry.py — 6 passed
tests/test_lsp_analysis_config.py — 10 passed
tests/test_lsp_completion_gateway.py — 3 passed
tests/test_packages.py — 5 passed
tests/test_runtime_availability.py — 4 passed
tests/test_lsp_websocket_completion.py — 4 passed (math WS, didChange flush, numpy/pandas/sklearn)
```

Mandatory labels (real Pyright, fake extraPaths on Windows; full `/opt/analysis-runtime` on EC2):

- math: sqrt / sin / cos
- numpy: array / mean / zeros
- pandas: DataFrame / read_csv
- sklearn: LinearRegression

Browser staging after image rebuild (cannot be claimed from this Windows host without EC2).

## EC2 deploy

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
  exec -w /app backend python scripts/diagnose_intellisense.py

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend pytest tests/test_environment_manager.py tests/test_lsp_websocket_completion.py tests/test_runtime_registry.py -v --tb=short
```

Do not recreate DB volumes. Do not start Judge0 unless required. Do not reinstall analysis wheels unless diagnose shows missing imports.

## Rollback

```bash
cd /opt/btccode/compiler-backend
git fetch origin
git checkout 44ea730 -- app/runtime app/services/lsp_service.py app/services/package_service.py frontend/src/services/lspClient.js frontend/src/hooks/usePyrightIntelliSense.js
# or: git revert <this-commit>
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  build backend frontend package-worker
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  up -d backend package-worker frontend proxy
```

## Remaining blockers

- Live EC2 `np.` items=0 until **backend image rebuild** with analysis-runtime PATH + this config engine.
- Full Monaco browser pass must be done on staging after deploy.
- Public untrusted Enhanced execution stays disabled.
