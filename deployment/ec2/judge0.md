# Judge0 on EC2 (private staging)

btcCode Studio’s app Compose stack **does not** include Judge0. Multi-language and Python Standard execution require a **separate** Judge0 CE install on the same host (or a private compiler host).

Enhanced Python uses the `enhanced-python` Compose service and does **not** need Judge0.

## Symptoms when Judge0 is missing

| Symptom | Meaning |
|---------|---------|
| `curl http://127.0.0.1:2358` → connection refused | Judge0 server not listening |
| `docker ps` shows no `judge0-*` containers | Judge0 Compose not started |
| Enhanced Python works | Expected — different engine |
| `/api/v1/health` → `judge0_status=unhealthy` | Backend cannot reach `JUDGE0_DOCKER_URL` |
| Studio shows Request Error / 503 for C/JS/Java | Engine unavailable (not a code bug) |
| Status `#6` + `Compilation time limit exceeded` | Judge0 **is** reachable but sandbox CPU/cgroup limits are too tight for that language |

## Required environment (app)

In `.env.ec2`:

```bash
JUDGE0_DOCKER_URL=http://host.docker.internal:2358
JUDGE0_URL=http://127.0.0.1:2358
JUDGE0_API_KEY=<token matching judge0.conf AUTHENTICATION_TOKEN>
```

`deployment/ec2/compose.ec2.staging.yaml` injects `JUDGE0_DOCKER_URL` into the backend.  
Never put `localhost` in `JUDGE0_DOCKER_URL`.

## Install / start Judge0 CE (same EC2, loopback only)

Use the official Judge0 CE release you already trust (example: v1.13.1). Do **not** publish `2358` on `0.0.0.0`.

```bash
# Example layout — adjust path to your install
sudo mkdir -p /opt/judge0 && cd /opt/judge0
# Place official judge0-v1.13.1 release files here (server, workers, db, redis, judge0.conf)

# Ensure HTTP bind is loopback in docker-compose (ports: "127.0.0.1:2358:2358")
docker compose up -d

curl -sS -o /dev/null -w "%{http_code}\n" http://127.0.0.1:2358/
# expect 200 or 401 (auth required) — not connection refused
```

Then recreate the Studio backend so it picks up env:

```bash
cd /opt/btccode/compiler-backend   # or your clone path
docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  up -d --force-recreate backend
```

## Verify from the backend container

```bash
docker compose \
  -f compose.yaml -f compose.staging.yaml -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  exec backend curl -sS -o /dev/null -w "%{http_code}\n" "$JUDGE0_URL/about" \
  || docker compose ... exec backend printenv JUDGE0_URL

curl -sS http://127.0.0.1:8080/api/v1/health
# expect judge0_status=healthy, languages_count>0

bash deployment/ec2/check-judge0.sh
```

## Security

- Bind Judge0 to `127.0.0.1` only.
- Do not open SG port 2358 to the internet.
- Do not disable Judge0 sandbox isolation to “fix” languages.
- Compilation time limits are Judge0 sandbox settings (`judge0.conf` / cgroup); tune carefully after measuring, do not disable isolation.

## Smoke (after Judge0 is healthy)

```bash
export BTCCODE_API_BASE=http://127.0.0.1:8080
python scripts/multi_language_execution_smoke.py --base "$BTCCODE_API_BASE" --pace 6.5
python scripts/developer_api_smoke.py --base "$BTCCODE_API_BASE" --pace 6.5
```
