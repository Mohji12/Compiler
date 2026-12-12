# Super Admin — verification & operations

## Roles

| Role | How assigned | Access |
|------|--------------|--------|
| Developer | Public `/api/v1/auth/register` | Dashboard + studio execute + own clients/keys |
| Super Admin | CLI `scripts/create_superadmin.py` only | `/admin/*` UI and `/api/v1/admin/*` |

Registration always forces `is_superuser=False`. Extra fields like `is_superuser` in the register body are ignored by the schema.

## Modified / added files (this phase)

### Backend
- `app/core/deps.py` — `get_current_super_admin` / `SuperAdmin`
- `app/services/auth_service.py` — `create_super_admin`
- `app/services/admin_service.py` — admin metrics, listings, activation, quotas, plans, audits
- `app/services/audit_service.py` — audit writer
- `app/services/studio_service.py` — JWT studio client + quota gate for IDE execute
- `app/api/v1/admin.py` — Super Admin routes
- `app/api/v1/router.py` — mounts admin router; JWT on `/execute` and `/submissions`
- `app/schemas/admin.py` — admin response models
- `scripts/create_superadmin.py` — interactive Super Admin bootstrap
- `tests/conftest.py` — `auth_headers` / `admin_headers`
- `tests/test_execute.py` — authenticated execute coverage
- `tests/test_admin_rbac.py` — RBAC, suspension, key revocation, plans/audit

### Frontend
- `frontend/src/routes/AdminRoute.jsx`
- `frontend/src/routes/AppRoutes.jsx` — `/admin/*` routes
- `frontend/src/layouts/AdminLayout.jsx`
- `frontend/src/components/admin/AdminSidebar.jsx`
- `frontend/src/services/adminApi.js`
- `frontend/src/pages/admin/*.jsx` — overview, developers, applications, api-keys, executions, subscriptions, infrastructure, audit-logs, settings
- `frontend/src/pages/auth/Login.jsx` — Super Admin redirect to `/admin`
- `frontend/src/components/dashboard/Navbar.jsx` — Super Admin menu link

### Docs
- `README.md` — Super Admin API table, startup, checklist
- `docs/SUPER_ADMIN.md` — this file
