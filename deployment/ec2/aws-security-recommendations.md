# AWS EC2 security recommendations (Phase 15.23)

**Do not apply automatically.** Review and change security groups / IAM via approved change control.

## Security groups

| Direction | Allow | Deny / avoid |
|-----------|-------|----------------|
| Inbound ALB/public | 443 (and 80→redirect) to proxy/ALB only | Direct 8000, 2358, 3306, 6379, 3001, 8090 |
| SSH | Your admin CIDR / SSM Session Manager preferred | `0.0.0.0/0` SSH |
| App → RDS | App SG → MySQL 3306 | Public RDS |
| App → Redis | App SG → 6379 | Public Redis |
| App → Judge0 | Private host/VPC only | Internet-facing Judge0 |

## Instance / IAM

- Prefer **SSM Session Manager** over standing SSH keys
- IMDSv2 required; hop limit 1
- Instance role: CloudWatch logs only — **no** Secrets Manager / RDS IAM that compiler workers can abuse
- Separate IAM/host for Judge0 if privileged workers remain

## Storage / backups

- EBS encryption on
- RDS encryption + automated backups
- No Judge0/MySQL/Redis published on host public IPs

## OS updates

- Unattended security updates or scheduled patch window
- Do not change kernel solely for Judge0 without change review

## Monitoring

- CloudWatch alarms: CPU, disk, 5xx, unhealthy targets
- Centralize app logs without passwords/API keys/source code
