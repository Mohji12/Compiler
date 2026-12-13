# Pyright live workspace initialization

## Exact root cause

Generated `pyrightconfig.json` in the **tenant** workspace was correct, but the live language server bound the **wrong root**.

Two cooperating mistakes:

1. **`PATH` prepended `/opt/analysis-runtime/bin`** (and `initializationOptions.pythonPath` pointed at that interpreter). Pyright treats the selected environment as the default workspace (`/opt/analysis-runtime`), then logs a file/directory error and **No source files found** — it never reads `data/lsp-workspaces/user_*/project_*/pyrightconfig.json`.

2. **`initializationOptions.extraPaths` + `autoSearchPaths: true`** plus stripped `rootPath` let the server fall back to FastAPI `/app` or the analysis venv instead of the authenticated project directory.

`didOpen`/`completion` URIs were already rewritten to tenant `main.py`, so the gateway looked fine while analysis ran against an empty default workspace.

## Fix

- Subprocess `cwd` = resolved tenant workspace; `rootUri` + `rootPath` = that directory (not client-supplied).
- Do not inject `pythonPath` / analysis venv onto `PATH`.
- `autoSearchPaths: false`; extraPaths only from generated `pyrightconfig.json` + `workspace/configuration` `python.analysis.extraPaths`.
- `workspaceFolders` still stripped (Windows stall). Gateway pumps unchanged.

## Modified files

- `app/runtime/environment_manager.py`
- `app/services/lsp_service.py`
- `app/api/v1/lsp.py`
- `frontend/src/services/lspClient.js`
- `tests/test_environment_manager.py`
- `tests/test_lsp_analysis_config.py`
- `reports/phase_pyright_workspace_bind.md`

## Tests

`pytest tests/test_environment_manager.py tests/test_lsp_analysis_config.py tests/test_lsp_websocket_completion.py` — **22 passed** locally, including:

- `test_pyright_env_does_not_hijack_workspace`
- `test_extra_paths_follow_project_runtime_not_default`
- Authenticated FastAPI WS math (`sqrt`/`sin`/`cos`)
- Authenticated FastAPI WS numpy (`mean`/`array`/`zeros`), pandas (`DataFrame`/`read_csv`), sklearn (`LinearRegression`) against a fake analysis site-packages

Browser/EC2: after this deploy, logs must show `lsp_gateway bind ... cwd=.../user_*/project_*` (not `/opt/analysis-runtime` or `/app`) and must not log **No source files found**. Real numpy/pandas/sklearn completions need the EC2 analysis-runtime packages after rebuild.
