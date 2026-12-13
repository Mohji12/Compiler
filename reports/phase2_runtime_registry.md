# Phase 2 — Centralized runtime registry

## Exact issue identified

Runtime identity was split across `RUNTIME_PROFILES`, `APPROVED_EXECUTION_PACKAGES`, DB slugs (`python-with-libs` vs `python-enhanced`), Judge0 language 71, Enhanced `/opt/runtime`, and analysis `/opt/analysis-runtime`. LSP and Package Manager could disagree on pins, extraPaths, and which interpreter Pyright should use.

## Files modified

- `app/runtime/registry.py` (new — source of truth)
- `app/runtime/approved_python_packages.py` (compatibility re-exports)
- `app/runtime/__init__.py`
- `app/services/lsp_service.py` (analysis paths + runtime id from registry)
- `app/services/package_service.py` (DB rows seeded from registry)
- `app/services/execution_dispatch.py` (`GET /runtimes` from registry specs)
- `app/schemas/runtimes.py` (analysis/execution fields)
- `tests/test_runtime_registry.py` (new)
- `reports/phase2_runtime_registry.md`

LSP WebSocket pump was not rewritten.

## Implementation details

One `RuntimeSpec` per canonical API id:

| id | python | packages | analysis extraPaths | execution |
|----|--------|----------|---------------------|-----------|
| `python-standard` | 3.8.1 | none | none | Judge0 language 71 |
| `python-enhanced` | 3.11.11 | numpy 1.24.4, pandas 2.0.3, scipy 1.10.1, sklearn 1.3.2, … | `/opt/analysis-runtime/lib/python3.11/site-packages` | `/opt/runtime/bin/python` |

Aliases (`python-with-libs`, `judge0-python-3.8.1-standard`) resolve to those two ids. DB `RuntimeEnvironment.slug` remains for existing rows but is filled from the registry.

## Automated test results

```
tests/test_runtime_registry.py — 6 passed
tests/test_runtime_availability.py — 4 passed
tests/test_lsp_analysis_config.py — 10 passed
tests/test_packages.py — 5 passed
======================= 25 passed in 12.05s ========================
```

Registry pins match `enhanced-python-executor/requirements-runtime.txt` (numpy 1.24.4, pandas 2.0.3, scipy 1.10.1, scikit-learn 1.3.2, Python 3.11.11).

## Remaining blockers

Phase 3 environment manager still needed so config generation always uses `RuntimeSpec.analysis` even when the FastAPI PATH is `/opt/venv`. Phase 2 does not by itself fix EC2 `items=0` until that manager + image rebuild (local PATH/config work already on `main`).

## Docker services to rebuild

None required for Phase 2 alone (Python modules only). Rebuild **backend** / **frontend** when deploying together with later phases.
