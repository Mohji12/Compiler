# Phase 12 — API Compatibility Report

Source: `data/openapi-snapshot.json` (captured from local FastAPI OpenAPI).

Auth notes:
- `/api/v1/developer/*` requires `X-API-Key`.
- Packages / projects / IntelliSense accept JWT **or** `X-API-Key`.
- Studio `/api/v1/execute` and `/api/v1/submissions` require JWT.
- WebSocket IntelliSense uses short-lived ticket query param (not permanent keys).

## Compiler

| Method | Path | Present | SDK mapping |
|--------|------|---------|-------------|
| `GET` | `/api/v1/developer/languages` | **YES** | yes |
| `POST` | `/api/v1/developer/execute` | **YES** | yes |
| `POST` | `/api/v1/developer/submissions` | **YES** | yes |
| `GET` | `/api/v1/developer/submissions/{submission_id}` | **YES** | yes |
| `GET` | `/api/v1/languages` | **YES** | yes |
| `POST` | `/api/v1/execute` | **YES** | yes |
| `POST` | `/api/v1/submissions` | **YES** | yes |
| `GET` | `/api/v1/submissions/{token}` | **YES** | yes |
| `GET` | `/api/v1/statuses` | **YES** | yes |

## Projects

| Method | Path | Present | SDK mapping |
|--------|------|---------|-------------|
| `POST` | `/api/v1/projects` | **YES** | yes |
| `GET` | `/api/v1/projects` | **YES** | yes |
| `GET` | `/api/v1/projects/{project_id}` | **YES** | yes |
| `PATCH` | `/api/v1/projects/{project_id}` | **YES** | yes |
| `DELETE` | `/api/v1/projects/{project_id}` | **YES** | yes |

## Packages

| Method | Path | Present | SDK mapping |
|--------|------|---------|-------------|
| `GET` | `/api/v1/packages/search` | **YES** | yes |
| `GET` | `/api/v1/packages/{package_name}` | **YES** | yes |
| `GET` | `/api/v1/packages/{package_name}/versions` | **YES** | yes |
| `GET` | `/api/v1/packages/runtime` | **YES** | yes |
| `GET` | `/api/v1/projects/{project_id}/packages` | **YES** | yes |
| `POST` | `/api/v1/projects/{project_id}/packages` | **YES** | yes |
| `DELETE` | `/api/v1/projects/{project_id}/packages/{package_name}` | **YES** | yes |
| `POST` | `/api/v1/projects/{project_id}/dependencies/install` | **YES** | yes |
| `POST` | `/api/v1/projects/{project_id}/dependencies/{package_name}/version` | **YES** | yes |
| `DELETE` | `/api/v1/projects/{project_id}/dependencies/{package_name}` | **YES** | yes |
| `GET` | `/api/v1/package-jobs/{job_id}` | **YES** | yes |
| `GET` | `/api/v1/projects/{project_id}/install-jobs/{job_id}` | **YES** | yes |
| `GET` | `/api/v1/projects/{project_id}/requirements` | **YES** | yes |
| `GET` | `/api/v1/projects/{project_id}/requirements.txt` | **YES** | yes |

## IntelliSense

| Method | Path | Present | SDK mapping |
|--------|------|---------|-------------|
| `GET` | `/api/v1/intellisense/status` | **YES** | yes |
| `POST` | `/api/v1/intellisense/ticket` | **YES** | yes |
| `POST` | `/api/v1/intellisense/completions` | **YES** | yes |
| `POST` | `/api/v1/intellisense/hover` | **YES** | yes |
| `POST` | `/api/v1/intellisense/signature` | **YES** | yes |
| `POST` | `/api/v1/intellisense/diagnostics` | **YES** | yes |
| `POST` | `/api/v1/intellisense/definition` | **YES** | yes |
| `GET` | `/api/v1/lsp/status` | **YES** | yes |
| `POST` | `/api/v1/lsp/ticket` | **YES** | yes |
| `POST` | `/api/v1/lsp/projects/{project_id}/refresh` | **YES** | yes |

## Usage

| Method | Path | Present | SDK mapping |
|--------|------|---------|-------------|
| `GET` | `/api/v1/developer/usage` | **YES** | yes |
| `GET` | `/api/v1/developer/quota` | **YES** | yes |

## Planned / missing endpoints

- POST /api/v1/intellisense/code-actions (not present)
- Dedicated package storage usage endpoint (not present; usage snapshot has package_ops counters)
- Browser scoped short-lived API token issuer endpoint (not present; JWT + tickets only)
- Language execute by name endpoint (SDK maps names client-side to language_id)

**Summary:** 40 target endpoints present, 0 missing from checklist.
