# Phase 16 — Custom Domain, SSL and Production Launch — Completion Report

**Date:** 2026-12-22  
**EC2 (documented):** `54.152.177.166` · path `/opt/btccode/compiler-backend`  
**Proposed domain (example only):** `compiler.xzintix.com` — **not assumed registered or under control**

## Final launch readiness recommendation

| Scope | Recommendation |
|-------|----------------|
| Config / docs / CI / deploy scripts | **Ready for operator use** |
| Live custom-domain + HTTPS cutover | **Not verified** — DNS/certs not issued in this phase |
| Public production with untrusted code | **NO-GO** (inherits Phase 15.23 Critical blockers) |
| Private staging on existing EC2 | Continue with loopback/`PROXY_BIND`; promote only after smoke + security gates |

## 1. Production architecture summary

```
DNS → (ACM/ALB preferred) → EC2 PROXY_BIND 127.0.0.1:8080
        Nginx: / → frontend, /api/ → backend (WS upgrade for LSP)
        Backend → MySQL/Redis (private), Judge0 (private), Enhanced (optional, default off)
```

Single-domain HTTPS; frontend uses relative `/api/v1`; LSP uses `wss://` same origin.

## 2. Created / modified files

### Created
- `deployment/ec2/dns-domain.md`
- `deployment/ec2/ssl-https.md`
- `deployment/ec2/deploy.sh`
- `deployment/ec2/launch-stages.md`
- `scripts/production_smoke.py`
- `scripts/backup/mysql_backup.sh`
- `.github/workflows/ci.yml`
- `.github/workflows/deploy-production.yml` (manual + Environment approval; **no auto SSH**)
- `reports/phase16_completion_report.md`

### Modified
- `deployment/ec2/env.ec2.production.example`
- `deployment/nginx/https.conf.template`
- `.env.production.example`
- `deployment/ec2/README.md`
- `docs/SDK.md`
- `frontend/src/pages/developer/Sdks.jsx` (docs link no longer hardcodes localhost)

## 3. DNS instructions

See `deployment/ec2/dns-domain.md`. Operator must create A/ALIAS records; **not applied automatically**.

## 4. Nginx configuration

Existing `deployment/nginx/default.conf` routes frontend, `/api/` (WS), docs, `/healthz`.  
HTTPS stubs: `deployment/nginx/https.conf.template`. Prefer ALB TLS termination.

## 5. SSL installation / renewal

See `deployment/ec2/ssl-https.md`. **Certificates not issued in this phase.**

## 6. Required environment variables

See `deployment/ec2/env.ec2.production.example` and `.env.production.example`  
(`PUBLIC_BASE_URL`, `CORS_ORIGINS`, `JWT_SECRET_KEY`, `DB_*`, `JUDGE0_*`, `ENABLE_API_DOCS=false`, `ENHANCED_PYTHON_ENABLED=false`, …).

## 7. GitHub Actions

| Workflow | Behavior |
|----------|----------|
| `ci.yml` | Backend subset tests, frontend build, SDK tests, compose config validate, audits (non-blocking) |
| `deploy-production.yml` | Manual `workflow_dispatch` + `production` Environment; prepares artifact; **operator runs deploy.sh on EC2** |
| `sdk-ci.yml` | Existing SDK CI |

## 8. EC2 deployment commands

```bash
cd /opt/btccode/compiler-backend
bash deployment/ec2/deploy.sh staging
# production:
CONFIRM_PRODUCTION=yes DEPLOY_SHA=<sha> bash deployment/ec2/deploy.sh production
```

## 9. Production smoke

```bash
export BTCCODE_BASE_URL=https://compiler.xzintix.com   # after DNS/TLS
export BTCCODE_API_KEY=...
python scripts/production_smoke.py
```

## 10. Backup / restore

`scripts/backup/mysql_backup.sh` + `deployment/ec2/backup-disaster-recovery.md`

## 11. Rollback

```bash
CONFIRM_PRODUCTION=yes DEPLOY_SHA=<previous> bash deployment/ec2/deploy.sh production
# or
bash deployment/ec2/update-rollback.sh rollback production <image-tag>
```

Never delete DB volumes.

## 12. Actual test results (this session)

| Check | Result |
|-------|--------|
| DNS for `compiler.xzintix.com` | **Not verified** (no DNS change) |
| Let's Encrypt / ACM issuance | **Not performed** |
| Deploy to `54.152.177.166` | **Not performed** (policy) |
| HTTPS / WSS on custom domain | **Not verified** |
| Multilang / Enhanced / IntelliSense on prod domain | **Not verified** |
| `python scripts/production_smoke.py --quick` @ `http://127.0.0.1:8080` | **passed=5 failed=0 skipped=2** (https_scheme, developer_api without key). Confirmed `/healthz`, `/`, `/api/v1/health/live`, `/ready` (DB+Judge0 healthy, 47 langs), auth rejects invalid login |

## 13. Remaining production blockers

1. Phase **15.23** Critical: Judge0 privileged workers; Enhanced network isolation; independent sandbox review  
2. Domain ownership + DNS + TLS not completed  
3. Judge0 historically missing/misrouted on EC2 (15.20) — multilang may still fail  
4. Open registration / distributed rate limits still residual for public SaaS  
5. Gitleaks/Trivy not in CI yet as hard gates  

## 14. Acceptance vs reality

Configuration and automation **prepared**. Live domain, certificate, and production smoke **not claimed successful**. Public launch remains blocked by security isolation gates.
