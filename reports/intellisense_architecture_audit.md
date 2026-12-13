# Phase 1 — IntelliSense architecture audit

**Scope:** inspect only. No Phase 2–10 implementation in this step.

**Repo:** `E:\compiler-backend` (`main` at `6c49ae7` vs `origin/main`).  
**Working tree:** uncommitted third-party resolution changes (PATH, `workspace/configuration` extraPaths, Dockerfile combined pip install). Those are **not on origin** and **not on EC2 until push + image rebuild**.

---

## 1. Exact issues identified

### 1.1 There is no unified environment manager

Runtime, execution, analysis, and IntelliSense are four loosely coupled layers with **different identifiers, interpreters, and package sources**. Nothing is a single source of truth that answers: “for this project + selected runtime, which Python, which site-packages, which pyrightconfig?”

| Concern | Where it lives today | Identifier / path |
|--------|----------------------|-------------------|
| API runtime profiles | `app/runtime/approved_python_packages.py` `RUNTIME_PROFILES` | `python-standard`, `python-enhanced` |
| DB runtime rows | `RuntimeEnvironment` via `package_service.ensure_default_runtimes` | slugs `judge0-python-3.8.1-standard`, `python-with-libs` |
| Execution Enhanced | `enhanced-python-executor` | `/opt/runtime/bin/python` |
| Analysis / Pyright | backend image + `lsp_service` | `/opt/analysis-runtime/bin/python` and `.../lib/python3.11/site-packages` |
| FastAPI app | backend image | `/opt/venv/bin/python` (PATH default) |
| Project analysis overlay | per-tenant workspace | `data/lsp-workspaces/user_{id}/project_{id}/.analysis-venv` |
| Studio runtime pick | `frontend` localStorage + `GET /runtimes` | `runtime_id` **not stored on PythonProject** |

LSP infers analysis runtime from **`PythonProject.python_version` only** (`3.11*` → enhanced, `3.8*` → standard) in `_runtime_id_for_project_version`. Studio `runtime_id` is an execute-time field, not an LSP field.

### 1.2 Three Python trees (verified by Dockerfiles)

1. **`/opt/venv`** — FastAPI + worker deps. No NumPy. First on `PATH` in the backend container (`Dockerfile` `ENV PATH="/opt/venv/bin:..."`).
2. **`/opt/analysis-runtime`** — copy of Enhanced pins + stubs for Pyright. Imported successfully on EC2 (NumPy 1.24.4, Pandas 2.0.3, SciPy 1.10.1, sklearn 1.3.2).
3. **`/opt/runtime`** — Enhanced executor image. User code runs here. Not visible to Pyright in the backend process.

Pyright-langserver is Node (`pyright@1.1.407`) spawned with `cwd` = tenant workspace. Unless PATH / `pythonPath` / `extraPaths` point at (2), the language server binds the interpreter in (1) and **cannot see third-party packages**. Stdlib (`math`) still works → matches EC2.

### 1.3 Reproduced third-party completion failure (EC2)

```
gateway->pyright(write-ok) method=textDocument/completion id=31
pyright->client id=31 result=True error=False items=0 duration_ms=1
gateway->browser(send-ok) id=31
```

Interpretation:

- Gateway, framing, stdin drain, stdout pump, and id matching **work**.
- `duration_ms=1` is not a hang. Pyright answered immediately because **`np` / `pd` were unknown names** (unresolved import).
- Contrast: `math.` returns real items (stdlib, no extraPaths required).

### 1.4 CLI vs stdio LSP vs authenticated WebSocket

| Path | What it proves | Third-party |
|------|----------------|-------------|
| `pyright` CLI typecheck | File analysis with `pyrightconfig.json`; **not** the langserver message loop | Can look “green” while LSP completion is empty |
| Standalone `pyright-langserver --stdio` + **minimal** initialize (`rootUri` + textDocument caps) + extraPaths | `math.` → **84 items** (`sqrt`/`sin`/`cos`) locally | Fake `ANALYSIS_SITE_PACKAGES` WS tests: `mean`/`array`/`zeros`, `DataFrame`/`read_csv`, `LinearRegression` **pass** |
| Same stdio + `workspaceFolders: true` | Initialize OK; **silent after didOpen**; completion timeout | N/A |
| Authenticated FastAPI WS (live uvicorn) | After stripping `workspaceFolders` + flushing `didChange`: `math.` **passes** | On EC2 live analysis-runtime: **items=0** until interpreter + configuration extraPaths are actually applied in the **running** image |

Fault is **not** “gateway drops the result”. Fault is **import resolution inside Pyright** for the live session.

### 1.5 Configuration generator vs live Pyright settings

`ensure_workspace_config()` writes `data/lsp-workspaces/user_*/project_*/pyrightconfig.json`:

- `pythonVersion` from project (`3.11` / `3.8`)
- top-level `extraPaths` only if `shared_site_package_paths()` finds an existing operator path
- `executionEnvironments[0].extraPaths` = shared + overlay (overlay skipped if venv is pip-only)
- **omits** `venv` / `venvPath` (those stalled completion on empty `.analysis-venv`)

Live Pyright **also** honors LSP `workspace/configuration`. Historically the gateway replied `[null, …]` then `[{}, …]`. Empty client `python.analysis.extraPaths` **overrides the file**. That is sufficient to produce unresolved `import numpy` and `items=0` even when disk `pyrightconfig.json` is correct.

`language-server/pyrightconfig.base.json` is a static template copied into the image; **runtime sessions do not load it**. They load the generated file in the tenant workspace `cwd`.

### 1.6 Other architectural gaps (Phase 2–10 backlog)

- **Duplicate package manifests:** `APPROVED_EXECUTION_PACKAGES`, `enhanced-python-executor/requirements-runtime.txt`, `language-server/requirements-analysis.txt`, DB `RuntimeEnvironment.preinstalled_packages`, seed catalogue. Drift is possible.
- **pandas-stubs** was incompatible with numpy 1.24.4 / pandas 2.0.3. Local uncommitted stubs file removes it; Dockerfile locally installs runtime+stubs in **one** pip transaction + `pip check` + import assert. EC2 already applied a similar Dockerfile correction — **do not overwrite** with the old two-step pip install.
- **Package Manager vs IntelliSense:** baked Enhanced packages are execution-ready without lockfile install; analysis still depends on shared extraPaths, not on locking numpy in the project. Overlay `.analysis-venv` is only for **non-baked** locked packages. Worker skips projects with `analysis_ready: true` even if pyrightconfig is stale until `refresh_analysis_workspaces.py`.
- **LSP lifecycle:** ticket TTL 120s; max 3 sessions/user (oldest dropped); completion abort cancels previous id; Monaco `didChange` race was fixed in `6c49ae7`. No JWT refresh on the WebSocket. `401` on REST clears the token (`apiClient.js`) but an open LSP socket is not disposed from that event.
- **Auth:** tickets are unguessable, consumed once, tenant workspace `user_{id}/project_{id}`; cross-tenant ticket is 403. Keep this.
- **Monaco providers:** completion, hover, signature. `definition()` exists on the client but **no** `registerDefinitionProvider`. Auto-import / local-variable quality is whatever Pyright returns once imports resolve.
- **REST IntelliSense** (`/api/v1/intellisense/*`) starts a **second** Pyright session per request (`intellisense_service`) — not the Studio WS session.

### 1.7 Faulty locations (do not confuse with the working gateway pumps)

| File | Role in the failure |
|------|---------------------|
| `app/services/lsp_service.py` | Config generation, PATH for Pyright, extraPaths discovery; session start uses FastAPI env unless analysis bin is prepended |
| `app/api/v1/lsp.py` `_gateway_handle_server_request` | `workspace/configuration` shape; initialize rewrite (`workspaceFolders` stall; extraPaths injection) |
| Backend `Dockerfile` `PATH=/opt/venv/bin:...` | Default interpreter for child Pyright |
| `frontend/src/services/lspClient.js` | Initialize + client-side configuration fallback |
| **Not** stdin/stdout queues in `bridge_lsp_websocket` | Already proven by matching ids and `math.` |

---

## 2. Inventory of existing components

### Runtime registry (split)

- `app/runtime/approved_python_packages.py` — API ids, pins, `normalize_runtime_id` aliases (`python-with-libs` → enhanced).
- `app/db/models/packages.py` `RuntimeEnvironment` — DB rows, different slugs.
- `app/services/execution_dispatch.py` `list_runtime_profiles` — live Judge0/Enhanced health; packages copied from `enhanced_preinstalled_packages()`.
- `app/runtime/language_catalog.py` — Judge0 language fallback; Python ids `{70, 71}`.

### Execution

- `app/services/execution_dispatch.py` `dispatch_execute`
- `app/services/enhanced_python_service.py` → HTTP to executor
- `enhanced-python-executor/app/runner.py` — `RUNTIME_PYTHON=/opt/runtime/bin/python`
- Judge0 left **untouched** (requirement)

### Package manager / worker

- `app/services/package_service.py` — projects, lockfile, `runtime_ready`, validate Enhanced execute vs baked pins
- `app/api/v1/packages.py`
- `app/workers/package_analysis_worker.py` — pip into `.analysis-venv` for non-shared locks; `analysis_ready`
- `scripts/seed_package_catalogue.py`
- `scripts/refresh_analysis_workspaces.py`

### Pyright / LSP

- `app/services/lsp_service.py` — tickets, sessions, config, overlay paths
- `app/api/v1/lsp.py` — authenticated WS bridge (keep)
- `app/api/v1/intellisense.py` + `intellisense_service.py` — REST + shared WS
- `frontend/src/services/lspClient.js`, `hooks/usePyrightIntelliSense.js`
- Tests: `tests/test_lsp_websocket_completion.py`, `test_lsp_completion_gateway.py`, `test_lsp_analysis_config.py`

### Images

- `Dockerfile` (backend: venv + analysis-runtime + node pyright)
- `Dockerfile.package-worker` (same analysis-runtime)
- `enhanced-python-executor/Dockerfile` (`/opt/runtime`)
- Compose does **not** share `/opt/analysis-runtime` as a volume; it is **baked into** backend/worker images. Restart without rebuild does not pick Dockerfile stub/pip-check fixes.

---

## 3. Implementation details (this phase)

No production code changes in Phase 1. This report is the deliverable.

**Git caution:** local modifications already implement pieces of Phases 4–5 (interpreter PATH, configuration extraPaths, combined pip install, stubs without pandas-stubs). They must be **reconciled with EC2 Dockerfile**, not reverted to sequential `pip install runtime` then `pip install stubs`.

---

## 4. Actual automated test results (local, real Pyright, not mocked)

From this workspace (Windows host; shared `/opt/analysis-runtime` **absent** unless tests inject a fake site-packages):

| Test | Result |
|------|--------|
| `test_a_direct_pyright_math_completion` | PASSED (`sqrt`/`sin`/`cos`) |
| `test_b_fastapi_websocket_math_completion` | PASSED (live uvicorn + auth ticket) |
| `test_b_websocket_completion_after_didchange_flush` | PASSED |
| `test_b_websocket_numpy_pandas_completions` (fake extraPaths; numpy/pandas/sklearn) | PASSED |
| `test_lsp_analysis_config` overlay extraPaths | PASSED after overlay fixture included a real package dir |
| EC2 live `np.` / `pd.` against real analysis-runtime | **items=0** (pre-deploy of uncommitted interpreter/config fix) |

Browser staging verification of numpy/pandas/sklearn is **blocked** until the analysis interpreter + configuration replies ship in a rebuilt backend image.

---

## 5. Remaining blockers (before Phase 2+)

1. **Deploy gap:** third-party PATH/`configuration`/Dockerfile fixes are local uncommitted (plus `reports/phase15_16_third_party_resolution.md`). EC2 still runs `6c49ae7` behavior unless those land.
2. **No single runtime registry** mapping execute interpreter, analysis interpreter, extraPaths, and capabilities.
3. **Project has `python_version` but not `runtime_id`** — LSP cannot follow Studio runtime independently of version string.
4. **Windows CI/dev cannot exercise real numpy extraPaths** without `ANALYSIS_SITE_PACKAGES`.
5. **Go-to-definition / auto-import UI** not wired in Monaco.
6. **JWT vs LSP ticket lifecycle** not unified (Phase 8).

---

## 6. Docker services to rebuild (when implementation starts)

When Phase 4–5 code ships:

- **backend** (Pyright + `/opt/analysis-runtime` + FastAPI)
- **package-worker** (same analysis-runtime)
- **frontend** (lspClient initialize / configuration)
- **proxy** only if frontend static is served through it

Do **not** rebuild Judge0. Do **not** recreate DB volumes. Enhanced executor rebuild only if `requirements-runtime.txt` pins change (they must stay 3.11.11 / numpy 1.24.4 / pandas 2.0.3 / scipy 1.10.1 / sklearn 1.3.2).

---

## Phase 2 entry criteria

Do not start a greenfield rewrite of `bridge_lsp_websocket`. Introduce a registry + environment manager that **existing** `lsp_service.ensure_workspace_config` / `start_session` / package worker **call**, so extraPaths, pythonPath, and runtime pins cannot drift again.

**Stop:** Phase 1 complete. Phases 2–10 not implemented in this step.
