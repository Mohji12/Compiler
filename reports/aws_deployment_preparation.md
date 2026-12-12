# AWS Deployment Preparation (Phase 14 → Phase 15)

**Status:** Documentation only — **no AWS resources provisioned** in Phase 14.

## Service mapping

| Local / Compose service | Proposed AWS target |
|-------------------------|---------------------|
| Nginx proxy + frontend | ALB (TLS via ACM) → EC2/ECS tasks or static hosting + API ALB |
| FastAPI backend | ECS Fargate or EC2 ASG |
| MySQL (staging container) | Amazon RDS MySQL (Multi-AZ) |
| Application Redis | ElastiCache Redis / compatible managed Redis |
| Language-server | Private ECS service (no public listener) |
| Package-worker | Private ECS service / worker task |
| Judge0 | **Dedicated isolated EC2** (or separate account/VPC) |
| Images | Amazon ECR |
| Secrets | AWS Secrets Manager |
| Logs / metrics | CloudWatch Logs + Metrics |
| DNS | Route 53 (or existing DNS) → ALB |

## Networking requirements

- Public subnet: ALB only
- Private subnets: backend, workers, language-server
- Isolated execution VPC or security-group locked subnet for Judge0
- Backend → Judge0 on private IP / internal NLB only
- No public security-group rules for MySQL, Redis, Pyright, or Judge0
- Egress from package-worker limited to approved package indexes (PyPI) where practical

## Production execution architecture (Judge0 / compilers)

The unofficial local Judge0 image used for experimentation is **not** production-approved.

Production execution must include:

1. Dedicated compiler host(s) separate from application DB credentials
2. Reviewed and supported execution image with provenance (image digest pinning)
3. Sandbox isolation beyond ordinary app containers (cgroups, seccomp, network deny-by-default)
4. Private network connectivity only from the API tier
5. Resource limits (CPU, memory, PIDs, disk, time)
6. Runtime security update process
7. Worker scaling + execution queue management
8. Network-restricted user code (no arbitrary egress)
9. Separate security review gate before accepting untrusted external code

**Do not allow external untrusted code execution until that review passes.**

## Secrets

- Map `JWT_SECRET_KEY`, `DB_PASSWORD`, `JUDGE0_API_KEY`, `REDIS_PASSWORD` to Secrets Manager
- Inject at task start via ECS secrets / SSM — never bake into images
- Rotate JWT and API keys with documented runbooks

## TLS

- ACM certificate on ALB
- Optional Nginx TLS template exists at `deployment/nginx/https.conf.template` for non-ALB deployments
- RDS TLS via `DB_SSL_CA`

## Prerequisites for Phase 15

- [ ] ECR repositories for `btccode/backend`, `frontend`, `language-server`, `package-worker`
- [ ] RDS instance + app user (non-root)
- [ ] Secrets Manager entries
- [ ] Execution cluster security review complete
- [ ] CloudWatch log groups + alarms
- [ ] Backup/PITR validated on RDS
