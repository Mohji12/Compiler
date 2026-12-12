# Python package management — deliverables

## Runtime compatibility (verified)

| Check | Result |
|-------|--------|
| Judge0 Python | language id `71` = **3.8.1** |
| `import numpy/pandas/requests/matplotlib` | **MISSING** in sandbox |
| Safe dynamic `pip` into Judge0 | **Not possible** with current architecture |
| Enhanced execution (`python-with-libs`) | **Disabled** (`execution_enabled=false`) |

See `PYTHON_RUNTIME_COMPATIBILITY.md`.

## What shipped

### Database (Alembic `a3c91e2f8b04`)
- `runtime_environments`
- `packages` / `package_versions`
- `python_projects`
- `project_dependencies`
- `package_install_jobs`
- `package_cache_metadata`

### Backend APIs
- `GET /api/v1/packages/runtime`
- `GET /api/v1/packages/search`
- `GET /api/v1/packages/{name}`
- `POST/GET/PATCH /api/v1/projects`
- `POST .../dependencies/install`
- `POST .../dependencies/{name}/version`
- `DELETE .../dependencies/{name}`
- `GET .../install-jobs/{id}`
- `GET .../requirements`
- Admin: `/api/v1/admin/packages/*`

### Frontend
- Code Studio **Packages** drawer (Python only)
- Super Admin `/admin/packages`

### Isolated service
- Scaffold only: `dependency_service/README.md` (no pip in FastAPI)

## Security limitations

- No arbitrary URLs, git, shell, or custom indexes
- No `pip` in the API process or Judge0 container
- Project ownership enforced (403 cross-user)
- Install success means **lockfile updated**, not **import works**
- Do not claim dynamic package execution until import tests pass on an enhanced runtime

## Local setup

```bash
alembic upgrade head
.\venv\Scripts\python.exe scripts\seed_package_catalogue.py
.\venv\Scripts\python.exe run.py
cd frontend && npm run dev
```

## Tests

```bash
.\venv\Scripts\python.exe -m pytest tests/test_packages.py -q
```

## Modified / added files (high level)

- `app/db/models/packages.py`
- `app/services/package_service.py`
- `app/api/v1/packages.py`
- `app/schemas/packages.py`
- `alembic/versions/a3c91e2f8b04_python_package_management_schema.py`
- `scripts/seed_package_catalogue.py`
- `dependency_service/README.md`
- `docs/PYTHON_RUNTIME_COMPATIBILITY.md`
- `docs/PACKAGE_MANAGEMENT.md`
- `frontend/src/components/PackageManagerDrawer.jsx`
- `frontend/src/components/EditorToolbar.jsx`
- `frontend/src/pages/Compiler.jsx`
- `frontend/src/pages/admin/Packages.jsx`
- `frontend/src/services/packagesApi.js`
- `frontend/src/routes/AppRoutes.jsx`
- `frontend/src/components/admin/AdminSidebar.jsx`
- `tests/test_packages.py`
- `README.md`
