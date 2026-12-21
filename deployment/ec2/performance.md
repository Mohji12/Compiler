# EC2 performance testing commands (Phase 15.22)

**Do not auto-run high-load tests on EC2.** Use a separate load-generator machine when measuring capacity. Stages above 10 users require `LOCUST_APPROVE_STAGE` after reviewing CPU/RAM/queue health.

## Check host resources

```bash
# CPU / memory / load
uptime
free -h
vmstat 1 5
# Disk
df -h
# Docker
docker stats --no-stream
docker compose -f compose.yaml -f compose.staging.yaml -f deployment/ec2/compose.ec2.staging.yaml ps
```

## Application health

```bash
curl -fsS http://127.0.0.1:8000/api/v1/health/live
curl -fsS http://127.0.0.1:8000/api/v1/health/ready
bash deployment/ec2/check-judge0.sh
# Redis (staging compose)
docker exec "$(docker ps -qf name=redis)" redis-cli ping
# MySQL
docker exec "$(docker ps -qf name=mysql)" mysqladmin ping -h127.0.0.1 -uroot -p"$MYSQL_ROOT_PASSWORD"
```

## Logs (no secrets / source code in paste bins)

```bash
docker compose logs --tail=200 backend
docker compose logs --tail=100 enhanced-python package-worker
```

## Local / load-generator Locust (safe)

```bash
pip install -r loadtests/requirements.txt
export BTCCODE_BASE_URL="https://<private-staging-host>"
export BTCCODE_API_KEY="<staging-only-key>"
export LOCUST_ENABLE_EXECUTE=1
export LOCUST_MAX_SUBMISSIONS=10
export LOCUST_ENABLE_ENHANCED=0
export LOCUST_ENABLE_MULTILANG=0
# Stage 1 only
python loadtests/run_progressive.py --max-stage 1
# Or baseline HTTP (no Locust)
python loadtests/baseline_http.py
```

## Higher concurrency (explicit approval)

```bash
# After reviewing docker stats / Judge0 / DB
export LOCUST_APPROVE_STAGE=25   # user count
python loadtests/run_progressive.py --max-stage 4
# Abort thresholds (load generator observed)
export LOCUST_ABORT_ERROR_RATE=0.05
export LOCUST_ABORT_P95_MS=5000
```

## Stop safely

```bash
# Headless Locust exits on --run-time or abort; Ctrl+C also stops
pkill -f "locust -f loadtests" || true
```

## Reports

```bash
ls -la reports/loadtests/
```

## Rollback performance-related changes

```bash
git status
git checkout -- <file>   # only for intentional perf edits
# Prefer reverting a single commit rather than resetting volumes
```

## Monitoring (private)

```bash
docker compose -f monitoring/docker-compose.monitoring.yaml --profile monitoring up -d
# Grafana/Prometheus bound to 127.0.0.1 only
```
