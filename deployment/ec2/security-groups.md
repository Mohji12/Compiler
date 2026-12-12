# Required security group rules

Do **not** expose execution services publicly.

## Private staging (single EC2)

| Direction | Port | Source | Purpose |
|-----------|------|--------|---------|
| Inbound | 22/tcp | Bastion / admin IP only | SSH |
| Inbound | 8080/tcp | VPN / private CIDR (optional) | App Nginx loopback preferred |
| Inbound | 443/tcp | VPN / private CIDR if TLS terminated on host | Optional |
| Outbound | 443/tcp | 0.0.0.0/0 | Image pulls, PyPI (package-worker) |
| Outbound | 80/tcp | 0.0.0.0/0 | Optional apt |

**Deny / never open publicly:** 3306 (MySQL), 6379 (Redis), 2358 (Judge0), 8090 (Enhanced Python), 3001 (language-server), 8000 (FastAPI).

Bind Compose published ports to `127.0.0.1` only when a host process must reach them.

## Split production architecture

### App SG

| Direction | Port | Source | Purpose |
|-----------|------|--------|---------|
| Inbound | 443/tcp | ALB SG | HTTPS |
| Inbound | 22/tcp | Bastion | SSH |
| Outbound | 3306/tcp | RDS SG | MySQL |
| Outbound | 6379/tcp | Redis SG | App Redis |
| Outbound | 2358/tcp | Compiler SG | Judge0 API |
| Outbound | 8090/tcp | Compiler SG | Enhanced executor |

### Compiler SG (Judge0 + Enhanced)

| Direction | Port | Source | Purpose |
|-----------|------|--------|---------|
| Inbound | 2358/tcp | App SG only | Judge0 |
| Inbound | 8090/tcp | App SG only | Enhanced Python |
| Inbound | 22/tcp | Bastion only | SSH |
| Outbound | deny-by-default except updates | curated | Prefer no user-code egress |

### Data SGs

- RDS: inbound 3306 from App SG only
- ElastiCache: inbound 6379 from App SG only
- Judge0 Redis/Postgres: private to compiler host; never shared with app Redis

## Cloud instance metadata

- Prefer IMDSv2 required on all EC2 instances
- Compiler workers must not receive IAM roles that can read app Secrets Manager entries
- Application secrets must never be injected into Enhanced Python / Judge0 worker containers
