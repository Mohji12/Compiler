# btcCode Studio — Docker deployment

## Quick start (local staging)

```powershell
# 1. Create staging secrets (do not overwrite your existing .env)
copy .env.staging.example .env.staging
# Edit .env.staging — set DB_PASSWORD, MYSQL_ROOT_PASSWORD, JWT_SECRET_KEY, JUDGE0_API_KEY, REDIS_PASSWORD

# 2. Build images
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging build

# 3. Start data plane + migrate
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d mysql redis
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging --profile migrate run --rm migrate

# 4. Start application stack
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d

# 5. Open loopback-only entry point
# http://127.0.0.1:8080
```

Ensure the existing Judge0 stack at `E:\judge0-local\judge0-v1.13.1` is running on port 2358. Backend uses `JUDGE0_URL=http://host.docker.internal:2358`.

## Service commands

```powershell
# Status / logs
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging ps
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging logs -f --tail=200

# Stop / start / restart
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging stop
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging start
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging restart backend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging restart frontend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging restart language-server
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging restart package-worker
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging restart proxy

# Rebuild one service
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging build backend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d --no-deps backend

# Tear down containers (keeps volumes)
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging down

# Tear down including staging volumes (DESTRUCTIVE to staging DB only)
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging down -v
```

## Image versioning

```powershell
docker build -t btccode/backend:0.1.0 -t btccode/backend:0.1.0-$(git rev-parse --short HEAD) .
docker build -f frontend/Dockerfile -t btccode/frontend:0.1.0 ./frontend
docker build -t btccode/language-server:0.1.0 ./language-server
docker build -f Dockerfile.package-worker -t btccode/package-worker:0.1.0 .
```

Do not push to public registries or AWS ECR during Phase 14.

## Networks

| Network | Purpose |
|---------|---------|
| `btccode_ingress` | Proxy ↔ host loopback |
| `btccode_app` | Proxy, frontend, backend, language-server |
| `btccode_data` | Backend / worker ↔ MySQL / Redis (internal) |
| `btccode_deps` | Package worker (+ outbound PyPI) |
| `btccode_compiler` | Backend ↔ Judge0 connectivity path |

Only `proxy` publishes `127.0.0.1:8080`.
