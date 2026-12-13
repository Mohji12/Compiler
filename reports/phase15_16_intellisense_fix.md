# Phase 15.16 — Synchronize Enhanced Python Runtime and Pyright Analysis Environment

## Exact root cause

1. **Wrong Pyright `pythonVersion`:** `ensure_workspace_config()` defaulted to `3.8`, and `start_session()` called it **without** the project’s `python_version`. Enhanced execution uses **Python 3.11.11** (`/opt/runtime`), so analysis stayed on 3.8.
2. **Empty per-project analysis venv:** `.analysis-venv` only had pip/setuptools. NumPy/Pandas/sklearn were never installed into analysis, and there was **no shared read-only site-packages** for the baked Enhanced set — so Monaco showed “No suggestions” for those modules.
3. **UI mismatch:** Runtime labels did not always surface `python_version` (3.11.11 for Enhanced). Memory `0`/`null` was shown as `0 KB` / `—` instead of **Unavailable**.
4. **Top-level `extraPaths` missing / overwritten:** Generated `pyrightconfig.json` only put shared site-packages under `executionEnvironments[].extraPaths`. EC2 confirmed Pyright needs **top-level** `extraPaths` for NumPy/Pandas. Manual top-level edits were wiped on backend restart / LSP ticket because `ensure_workspace_config()` rewrote the file without that key.

## What changed

| Area | Change |
|------|--------|
| Analysis config | Runtime-aware `pythonVersion` (`3.11` Enhanced / `3.8` Standard); always rewrite `pyrightconfig.json` on ticket/session/refresh |
| Shared deps | Immutable `/opt/analysis-runtime` with Enhanced pins + type stubs; exposed via `ANALYSIS_SITE_PACKAGES` → Pyright `extraPaths` |
| Overlays | Per-project `.analysis-venv` only installs **non-baked** locked packages |
| Package seed | Does **not** re-approve `blocked` packages/versions |
| Install jobs | Set `analysis_ready=False` so the package worker refreshes analysis |
| Frontend | Enhanced shows Python 3.11.11; memory unavailable; completion list + cancel/timeout |
| Isolation | Unchanged tenant workspace paths `user_{id}/project_{id}`; cross-user tickets still 403 |

## Modified / added paths

- `app/services/lsp_service.py`
- `app/services/package_service.py`
- `app/schemas/packages.py`
- `language-server/pyrightconfig.base.json`
- `language-server/requirements-analysis.txt`
- `language-server/requirements-analysis-stubs.txt`
- `Dockerfile`
- `Dockerfile.package-worker`
- `scripts/seed_package_catalogue.py`
- `scripts/refresh_analysis_workspaces.py`
- `docs/PACKAGE_CATALOGUE_SEED.md`
- `frontend/src/utils/runtimeSelection.js`
- `frontend/src/components/ExecutionStats.jsx`
- `frontend/src/components/EditorToolbar.jsx`
- `frontend/src/pages/Compiler.jsx`
- `frontend/src/services/lspClient.js`
- `frontend/src/hooks/usePyrightIntelliSense.js`
- `tests/test_lsp_analysis_config.py`
- `reports/phase15_16_intellisense_fix.md`

## Docker images to rebuild

Rebuild and redeploy (Judge0 left **stopped**):

1. `backend` (Dockerfile — includes `/opt/analysis-runtime` + Pyright)
2. `package-worker` (Dockerfile.package-worker — same shared analysis env)
3. `frontend` / `proxy` (static assets with runtime label + memory UI)

Do **not** rebuild Judge0. Do **not** recreate DB volumes.

Enhanced executor image (`enhanced-python-executor`) is unchanged if pins already match `requirements-runtime.txt`.

## Package catalogue initialization

```bash
cd /opt/btccode/compiler-backend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/seed_package_catalogue.py
```

Safe to re-run; blocked admin decisions are preserved.

## Existing analysis workspace refresh

```bash
cd /opt/btccode/compiler-backend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/refresh_analysis_workspaces.py
```

Then either wait for `package-worker` poll (~15s) or:

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python -c "print('worker will pick analysis_ready=False projects')"
```

Optional per-project API: `POST /api/v1/lsp/projects/{id}/refresh` (authenticated owner).

## EC2 deployment commands

```bash
cd /opt/btccode/compiler-backend
git pull

# Keep Judge0 stopped — do not start judge0 services
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  build backend package-worker frontend

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  up -d backend package-worker frontend proxy redis mysql

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/seed_package_catalogue.py

docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/refresh_analysis_workspaces.py
```

Verify:

```bash
# LSP status should report shared_analysis + enhanced 3.11.11
curl -sS -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8080/api/v1/lsp/status

# Inside backend: shared site-packages present
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec backend ls /opt/analysis-runtime/lib/python3.11/site-packages | head

# Project pyrightconfig after opening Code Studio / issuing ticket
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec backend cat /app/data/lsp-workspaces/user_*/project_*/pyrightconfig.json | head
```

Expected `pyrightconfig.json` fragment for Enhanced projects (**top-level** `extraPaths` required):

```json
{
  "pythonVersion": "3.11",
  "venv": ".analysis-venv",
  "extraPaths": [
    "/opt/analysis-runtime/lib/python3.11/site-packages"
  ],
  "executionEnvironments": [
    {
      "root": ".",
      "extraPaths": ["/opt/analysis-runtime/lib/python3.11/site-packages"]
    }
  ]
}
```

## Acceptance checks

| Check | Expected |
|-------|----------|
| `math.sqrt` | Stdlib completion |
| `numpy.array` / `mean` / `zeros` | Via shared analysis paths (no per-user pip of numpy) |
| `pandas.DataFrame` / `read_csv` | Same |
| `sklearn.linear_model` | Same |
| User functions / locals | Pyright workspace analysis |
| Cross-user ticket | 403 |
| Enhanced execute | Still `/opt/runtime` 3.11.11 baked set |
| Memory metric null/0 | UI shows **Unavailable** |
| Runtime label Enhanced | Includes **Python 3.11.11** |

## Test results (local)

| Suite | Result |
|-------|--------|
| `npm run build` (frontend) | **passed** |
| `tests/test_lsp_analysis_config.py` (incl. top-level extraPaths persistence) | **9 passed** |
| `tests/test_lsp.py` + `tests/test_runtime_availability.py` | **7 passed** |
| Pyright config smoke (`ensure_workspace_config` → `3.11`) | **passed** |

```bash
.\venv\Scripts\python.exe -m pytest tests/test_lsp_analysis_config.py tests/test_lsp.py -q
```

Full Monaco completion against live Pyright (numpy/pandas/sklearn) requires the rebuilt backend image with `/opt/analysis-runtime` on staging EC2.

## Notes / non-goals preserved

- FastAPI `/opt/venv` remains separate from analysis and execution.
- No arbitrary dynamic package execution; only baked Enhanced pins execute.
- Auth, quotas, CSP, sandbox, and tenant isolation unchanged.
- EC2 credentials, Judge0 config, and database volumes not modified.
