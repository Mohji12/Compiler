# Phase 15.17 — Package Manager Verification and Enhancement

## 1. Existing architecture assessment

Package Manager already had the right shape: approved catalogue in MySQL, project lockfiles, install jobs that **never pip into FastAPI or Judge0**, overlay analysis via `lsp_service.refresh_project_packages` / `package_analysis_worker`, and pins from `app/runtime/registry.py`.

Gaps were product/API completeness, not a missing second service:

- Preinstalled discovery was split across search flags and DB `preinstalled_packages` without a verified list + import names.
- `GET /packages/{name}` omitted availability fields.
- Import aliases (`sklearn` ↔ `scikit-learn`) were ad hoc.
- Incompatible baked pins could be locked.
- Package Manager UI had only Available + Installed; no Preinstalled tab, weak status copy, no analysis retry.
- LSP did not soft-reconnect after package refresh while preserving the editor buffer.

`dependency_service/` remains a scaffold; production path stays FastAPI + package-worker.

## 2. Identified issues

| Issue | Severity | Resolution |
|-------|----------|------------|
| No authoritative preinstalled discovery API | High | `GET /packages/runtime` → `preinstalled_packages` + `analysis_environment` |
| Import vs distribution name confusion | High | Registry `DISTRIBUTION_IMPORT_NAMES` / `IMPORT_TO_DISTRIBUTION` |
| Detail endpoint missing availability | Medium | `package_detail_dict` shared by search + GET |
| Wrong baked version could be locked | High | Hard reject with failed job; lock unchanged |
| Overlay pip failure left unclear status | Medium | Mark deps `failed`, keep `analysis_ready=false`, `rolled_back` |
| UI could not show baked set / retry analysis | High | Three tabs + Retry analysis |
| LSP restart mid-typing | Medium | `btccode:packages-changed` with typing guard |
| Duplicate lock noisy | Low | Idempotent success with `details.duplicate` |

## 3. Modified files

- `app/runtime/registry.py`
- `app/runtime/environment_manager.py`
- `app/services/package_service.py`
- `app/services/lsp_service.py`
- `app/services/enhanced_python_service.py`
- `app/api/v1/packages.py`
- `app/schemas/packages.py`
- `frontend/src/components/PackageManagerDrawer.jsx`
- `frontend/src/services/packagesApi.js`
- `frontend/src/hooks/usePyrightIntelliSense.js`
- `frontend/src/pages/Compiler.jsx`
- `tests/test_package_manager_phase15_17.py`
- `reports/phase15_17_package_manager_completion.md`

## 4. API changes

- `GET /api/v1/packages/runtime` adds:
  - `preinstalled_packages[]` (name, version, import_name, analysis/execution flags, disk verify when present)
  - `analysis_environment` (from `environment_health`)
- `GET /api/v1/packages/search` and `GET /api/v1/packages/{name}` include `import_name`, `baked_version`, availability fields; search matches import aliases (e.g. `sklearn`).
- Install job rejects Enhanced baked pin mismatches (`status=failed`, no lock mutation).
- Duplicate same-version install → `succeeded` + `details.duplicate`.
- `POST /api/v1/lsp/projects/{id}/refresh` returns `reconnect_lsp_recommended`, `extra_paths`; failed overlay pip returns `rolled_back` and does not set `analysis_ready`.
- Project dependency payloads include `runtime_preinstalled`, `import_name`.

## 5. Database changes

None. No new tables. Existing lockfile JSON / install job `details` carry rollback snapshots and flags.

## 6. Automated test results

```
pytest tests/test_package_manager_phase15_17.py tests/test_packages.py \
  tests/test_environment_manager.py tests/test_runtime_registry.py
→ 27 passed
```

Coverage includes: alias map, preinstalled discovery, sklearn search, detail availability, baked-version rejection, duplicate install, ownership isolation, JWT gate, version listing, registry pins.

## 7. Browser / live gateway results

Against authenticated `http://127.0.0.1:8080` (tunnel to staging):

| Check | Result |
|-------|--------|
| Tenant `rootUri` | `file:///app/data/lsp-workspaces/user_*/project_*` |
| Session `extraPaths` | `/opt/analysis-runtime/lib/python3.11/site-packages` |
| `math.` | 84 items (`sqrt`/`sin`/`cos`) |
| `np.` | 639 items (`mean`/`array`/`zeros`) |
| `pd.` | 143 items (`DataFrame`/`read_csv`) |
| `linear_model.` | 77 items (`LinearRegression`) |

Monaco browser (Code Studio, **IntelliSense: Ready**):

| Trigger | Suggest samples |
|---------|-----------------|
| `np.` | `abs`, `absolute`, `add`, … |
| `pd.` | `annotations`, `api`, `array`, `ArrowDtype`, … |
| `LinearRegression().` | `coef_`, `fit`, `fit_intercept`, … |

Authenticated WS probe + Monaco both confirm NumPy / Pandas / scikit-learn IntelliSense on the live gateway.

## 8. Known limitations

- Transitive declared deps outside the approved catalogue are warnings (`conflict` job status) — never auto-installed.
- Overlay pip still uses PyPI from the analysis worker/API path; wheel cache table is unused.
- Enhanced execution still requires matching baked pins; locking a non-baked package ≠ executable.
- Package Manager UI changes need frontend image rebuild to appear on EC2 Studio.
- Container restart persistence of lockfiles depends on MySQL; overlay `.analysis-venv` is on the `lsp_workspaces` volume and may need worker refresh after volume loss.

## 9. Required Docker services to rebuild

- `backend` (API + LSP gateway)
- `frontend` (Package Manager UI + IntelliSense reconnect)
- `package-worker` (same analysis-runtime bake; only if worker image is stale)

Do **not** rebuild/restart Judge0. Do **not** delete volumes.

## 10. EC2 deployment commands

```bash
cd /opt/btccode/compiler-backend
git fetch origin
git checkout main
git pull --ff-only
docker compose build backend frontend package-worker
docker compose up -d backend frontend package-worker
docker compose exec -w /app backend python scripts/diagnose_intellisense.py
```

Optional smoke:

```bash
docker compose exec -w /app backend python scripts/_check_live_intellisense.py http://127.0.0.1:8000
```

## 11. Rollback instructions

```bash
cd /opt/btccode/compiler-backend
git checkout v0.2.0-intellisense-stable   # or previous known-good SHA
docker compose build backend frontend package-worker
docker compose up -d backend frontend package-worker
```

No DB migration to reverse. Judge0 / MySQL / Redis volumes untouched.

## Pins preserved

- Python 3.11.11
- NumPy 1.24.4
- Pandas 2.0.3
- SciPy 1.10.1
- scikit-learn 1.3.2
