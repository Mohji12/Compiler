# EC2 Deployment Guide — btcCode Studio

**Status:** Preparation only. This guide does **not** provision AWS resources automatically.

## Phase 16 — domain / TLS / launch

| Doc | Purpose |
|-----|---------|
| `dns-domain.md` | DNS A/ALIAS records, single-domain URLs |
| `ssl-https.md` | ACM+ALB (preferred) or Let's Encrypt |
| `deploy.sh` | Safe deploy (no volume wipe; production needs `CONFIRM_PRODUCTION=yes`) |
| `launch-stages.md` | Internal → invited → beta → public |
| `../nginx/https.conf.template` | On-host TLS / ACME stubs |

```bash
# Safe deploy (staging)
bash deployment/ec2/deploy.sh staging

# Production (manual confirmation; does not change DNS)
CONFIRM_PRODUCTION=yes DEPLOY_SHA=<approved> bash deployment/ec2/deploy.sh production
BASE_URL=https://compiler.xzintix.com BTCCODE_API_KEY=... python scripts/production_smoke.py
```

## Deployment models

### A) Private staging (single EC2)

One Ubuntu EC2 host runs the app Compose stack (proxy, frontend, backend, MySQL, Redis, language-server, package-worker, enhanced-python). Judge0 is **not** part of app Compose — install/start CE separately on the **same** host for trusted internal testing only, bound to `127.0.0.1` (see `deployment/ec2/judge0.md`).

- Entry: Nginx on host → `127.0.0.1:8080` or private ALB
- Do **not** publish MySQL, Redis, Judge0, Enhanced Python, or language-server publicly

### B) Commercial production (split architecture)

| Tier | Host / service | Notes |
|------|----------------|-------|
| App | EC2/ASG or ECS | Frontend + API + workers |
| Data | RDS MySQL + ElastiCache | Managed |
| Compiler | **Separate EC2/VPC** | Judge0 + Enhanced executor only |
| Edge | ALB + ACM TLS | Public HTTPS to app only |

Untrusted public code execution requires an **independent** isolation review beyond ordinary Docker.

## Quick path (private staging)

```bash
# On a fresh Ubuntu 22.04/24.04 EC2 (private subnet or SSH-restricted)
sudo bash deployment/ec2/install-ubuntu.sh
sudo bash deployment/ec2/install-docker.sh
# log out/in so docker group applies, or: newgrp docker

cd /opt/btccode   # or your clone path
cp deployment/ec2/env.ec2.staging.example .env.ec2
# edit secrets — never commit .env.ec2

bash deployment/ec2/startup.sh staging
bash deployment/ec2/health-check.sh
```

## Exact Compose commands

```bash
# Staging (app + local MySQL/Redis + enhanced-python)
docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  up -d

# Migrate
docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  --profile migrate run --rm migrate

# Production-shaped app overlay (expects managed DB/Redis + private compiler URL)
docker compose \
  -f compose.yaml \
  -f compose.production.yaml \
  -f deployment/ec2/compose.ec2.production.yaml \
  --env-file .env.ec2.production \
  up -d
```

## Related scripts

| Script | Purpose |
|--------|---------|
| `install-ubuntu.sh` | Base packages, firewall hints, dirs |
| `install-docker.sh` | Docker Engine + Compose plugin |
| `startup.sh` | Build/migrate/up for staging or production profile |
| `health-check.sh` | Live/ready/frontend + Judge0 health |
| `check-judge0.sh` | Host :2358, containers, backend `JUDGE0_URL`, Studio health |
| `judge0.md` | Start/verify Judge0 CE on EC2 (loopback only) |
| `update-rollback.sh` | Image update + rollback helpers |
| `backup-restore.md` | MySQL backup/restore |
| `migrate.md` | Alembic via Compose migrate profile |
| `security-groups.md` | Required SG rules |

## Non-goals

- Automatic AWS provisioning
- Public exposure of execution services
- Claiming production readiness for untrusted code
