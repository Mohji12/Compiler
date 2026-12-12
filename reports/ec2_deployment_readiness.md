# EC2 Deployment Readiness

**Date:** 2026-12-13  
**AWS auto-deploy:** No  
**Artifacts:** `deployment/ec2/`

## Objective

Prepare a **secure private EC2 staging** deployment. Public access only after production execution isolation is independently reviewed.

## Recommended EC2 resources (private staging)

| Resource | Suggestion |
|----------|------------|
| Instance | Ubuntu 22.04/24.04 LTS, `t3.large` or larger (8GB+ RAM recommended) |
| Disk | 40–80 GB gp3 |
| Network | Private subnet + bastion/VPN |
| Elastic IP | Optional (prefer private only) |
| IAM | SSM Session Manager preferred; no broad Secrets access on compiler roles |

### Commercial split (production target)

| Host | Workloads |
|------|-----------|
| App EC2/ASG | proxy, frontend, backend, language-server, package-worker |
| Compiler EC2 | Judge0 + Enhanced Python only |
| RDS MySQL | Application DB |
| ElastiCache Redis | Application Redis (not Judge0 Redis) |

## Required environment variables

See:

- `deployment/ec2/env.ec2.staging.example`
- `deployment/ec2/env.ec2.production.example`
- `.env.production.example`

Critical keys (values never committed):

`DB_PASSWORD`, `MYSQL_ROOT_PASSWORD`, `JWT_SECRET_KEY`, `REDIS_PASSWORD`, `JUDGE0_API_KEY`, `JUDGE0_URL`, `ENHANCED_PYTHON_URL`, `ENHANCED_PYTHON_ENABLED`, `CORS_ORIGINS`, `PUBLIC_BASE_URL`

## Security group summary

Full table: `deployment/ec2/security-groups.md`

**Must not be public:** 3306, 6379, 2358, 8090, 3001, 8000  
**Optional private:** 8080/443 to VPN CIDR  
**Admin:** 22 from bastion only

## Exact deployment commands (private staging)

```bash
# 1) Host prep
sudo bash deployment/ec2/install-ubuntu.sh
sudo bash deployment/ec2/install-docker.sh
# re-login for docker group

# 2) Place code under /opt/btccode and create env
cd /opt/btccode
cp deployment/ec2/env.ec2.staging.example .env.ec2
# edit secrets

# 3) Start Judge0 separately on loopback (trusted local image) if used
# (existing Judge0 compose; do not modify judge0.conf casually)

# 4) Start app
bash deployment/ec2/startup.sh staging

# 5) Verify
BASE_URL=http://127.0.0.1:8080 bash deployment/ec2/health-check.sh
```

### Compose equivalent

```bash
docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  up -d
```

## Migrations / backups / updates

| Task | Doc / script |
|------|----------------|
| Migrate | `deployment/ec2/migrate.md` |
| Backup/restore | `deployment/ec2/backup-restore.md` |
| Update/rollback | `deployment/ec2/update-rollback.sh` |
| Nginx/TLS notes | `deployment/ec2/nginx.md` |

## Production blockers (must clear before public)

1. Independent execution isolation review (gVisor/Firecracker/nsjail-class) — see `phase14_2_security_review.md`
2. Replace unofficial Judge0 with reviewed execution stack (or accept Enhanced-only after review)
3. Managed DB/Redis + Secrets Manager
4. TLS at ALB/ACM
5. Image CVE scanning (backend, enhanced-python, frontend)
6. Keep `ENHANCED_PYTHON_ENABLED=false` for public traffic until (1) passes
7. Authenticate/harden submission token polling (open medium finding from security assessment)

## Explicit non-actions

- No AWS resources created by this phase
- No overwrite of developer `.env` / Judge0 conf / Docker volumes
- No claim of public production readiness
