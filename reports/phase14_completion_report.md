# Phase 14 Completion Report — Docker Packaging & Staging Fixes

**Project:** btcCode Studio  
**Date:** 2026-12-12  
**Verdict:** **Phase 14 staging functionality required by this phase is PASS.** Packaging deliverables are in place; IntelliSense 503 resolved; approved package catalogue seeded; Judge0 connectivity restored via `host.docker.internal`; end-to-end checks at `http://127.0.0.1:8080` passed for trusted staging accounts. **Not production-ready for untrusted external code. AWS not deployed.**

## Deliverables

| Item | Status |
|------|--------|
| Infrastructure audit | `reports/phase14_infrastructure_audit.md` |
| FastAPI / frontend / language-server / package-worker Dockerfiles | Present |
| Compose base / staging / production | Present |
| Nginx reverse proxy | `deployment/nginx/*` |
| Env templates (`.env` not overwritten) | Present |
| Staging + security/backup reports | under `reports/` |
| Package catalogue seed script | `scripts/seed_package_catalogue.py` (also copied into backend image) |
| Staging integration evidence | `reports/staging_integration_report.md` |

## Issues resolved in this continuation

### 1. IntelliSense HTTP 503 / Pyright disconnect — PASS

| Field | Detail |
|-------|--------|
| Test | Completions, hover, signature, user-defined symbols via `/api/v1/intellisense/*` |
| Expected | HTTP 200 with real Pyright results (not stubs) |
| Actual | Completions for `math.sqrt`/`sin`, hover docs, signature `(x: …) -> float`, `greet` completion |
| Root cause | Pyright CLI wrappers from npm `bin` broke under container Node (`MODULE_NOT_FOUND`); process exited → session disconnect → 503 |
| Fix | Launch via `node …/pyright-langserver.js`; durable wrappers in backend image; early-exit detection in LSP service |
| Limitations | Idle session TTL; analysis packages need `/lsp/projects/{id}/refresh` |

### 2. Approved package catalogue — PASS

| Field | Detail |
|-------|--------|
| Test | Idempotent seed; search; install job; analysis pip; IntelliSense; remove; refresh |
| Expected | 10 curated approved packages; install into analysis-venv only |
| Actual | numpy, pandas, matplotlib, scipy, scikit-learn, seaborn, requests, sympy, biopython, pillow approved; numpy IntelliSense (array/zeros/…) after refresh; pandas removed successfully after bugfix |
| Root cause (empty catalogue) | No seed applied to staging DB |
| Fix | Ran `seed_package_catalogue.py` against staging MySQL; Dockerfile now includes script for future images |
| Root cause (remove 500) | `_rebuild_lockfile` iterated a deleted `ProjectDependency` identity |
| Fix | `db.expire(project, ["dependencies"])` before rebuild; set `analysis_ready=false` |
| Limitations | Versions are security-reviewed pins for analysis Python **3.11**, not arbitrary latest; **Judge0 cannot import** locked packages without enhanced runtime |

### 3. Judge0 connectivity — PASS

| Field | Detail |
|-------|--------|
| Test | `/about` with auth from host + backend container; ready probe; multi-language execute; async submission |
| Expected | Backend reaches Judge0 without using container `localhost` |
| Actual | `JUDGE0_URL=http://host.docker.internal:2358`; ready `judge0: healthy`; Python/JS/C++/Java Accepted; async `42` |
| Root cause | Host Judge0 compose was stopped (Exited 255) |
| Fix | `docker compose up -d` in `E:\judge0-local\judge0-v1.13.1` — **no conf/credential changes**; still bound to `127.0.0.1:2358` |
| Limitations | External stack must be started separately; not on Compose app network |

### 4. End-to-end staging — PASS (trusted)

Covered: frontend, register/login, DB, developer + super-admin dashboards, API keys, sync/async execute, packages, IntelliSense, WS LSP session, Python/JS SDKs, React editor artifact, persistence after backend restart. See staging report for row-level evidence.

## Explicit non-claims

- AWS not provisioned or deployed  
- Judge0 Compose / `judge0.conf` not modified  
- Existing host `.env` not overwritten  
- Docker volumes / DB rows not deleted  
- Credentials not exposed in reports  
- **Untrusted public code execution not approved**

## Production compiler isolation review (required before untrusted code)

Before accepting untrusted external submissions in production:

1. Treat Judge0 (or any compiler fleet) as a **separate security domain** with cgroup/network/filesystem isolation verified under load.
2. Do **not** enable enhanced preinstalled library runtimes without an allowlist, image SBOM, and egress controls.
3. Keep package analysis venvs strictly off the public execution path (current design).
4. Confirm quota, authn/authz, audit, and rate limits under adversarial input.
5. Complete image CVE scanning (Trivy) and secret management (no keys in images).

## Operator notes

```powershell
# App staging
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d

# External Judge0 (unchanged conf)
Set-Location E:\judge0-local\judge0-v1.13.1
docker compose up -d

# Seed approved catalogue (idempotent) inside backend
docker exec -w /app btccode-backend-1 python scripts/seed_package_catalogue.py
```

## Remaining before Phase 15 / AWS

1. Production isolation review (above)  
2. Trivy (or equivalent) image scans  
3. Secrets Manager / Parameter Store mapping  
4. Enhanced runtime decision (if third-party imports required at execute time)  
5. Formal Super Admin bootstrap runbook in each environment (`scripts/create_superadmin.py`)
