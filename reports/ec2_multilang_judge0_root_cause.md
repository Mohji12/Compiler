# EC2 Multi-Language Execution Failure — Root Cause Report

**Date:** 2026-12-21  
**Git tip (this fix):** see push after commit  
**Local verification host:** Windows staging `http://127.0.0.1:8080` (Judge0 CE present)

## 1. Exact root cause

**Primary (EC2):** Judge0 CE is **not running** on the instance (no `judge0-*` containers; `127.0.0.1:2358` connection refused).  
The Studio app Compose stack **never starts Judge0**. Multi-language / Python Standard require a **separate** Judge0 install on loopback. Enhanced Python keeps working because it uses the Compose `enhanced-python` service.

**Secondary (config trap):** `deployment/ec2/compose.ec2.staging.yaml` previously set  
`JUDGE0_URL: ${JUDGE0_URL:-...}`. If `.env.ec2` contained `JUDGE0_URL=http://localhost:2358`, the **backend container** called its own localhost → connection refused even when Judge0 was up on the host. Fixed to use `JUDGE0_DOCKER_URL` (same pattern as Phase 15.19 local fix).

**Tertiary (when Judge0 is up but under-powered):** Java status `#6` with message **`Compilation time limit exceeded`** is emitted by **Judge0’s sandbox**, not FastAPI. FastAPI was forwarding Judge0’s status_id=6 / compile message. This is a resource/cgroup limit, not “Java missing” and not a frontend bug.

## 2. Execution engine per language

| Language / path | Engine |
|-----------------|--------|
| Python + `runtime_id=python-enhanced` | `enhanced-python` Compose service |
| Python + `python-standard` / omitted | Judge0 CE (`JUDGE0_URL` / `JUDGE0_DOCKER_URL`) |
| C, C++, Java, JS, TS, C#, Go, Rust, PHP, Ruby, … | Judge0 CE only |
| Non-Python must **not** use Enhanced | Enforced in `dispatch_execute` |

Language IDs come from live `GET /api/v1/languages` (Judge0 catalog). Frontend sends `language_id` + optional `runtime_id` (Python only).

## 3. Modified files

| File | Change |
|------|--------|
| `deployment/ec2/compose.ec2.staging.yaml` | `JUDGE0_URL` ← `JUDGE0_DOCKER_URL` (no localhost trap) |
| `deployment/ec2/env.ec2.staging.example` | Document `JUDGE0_DOCKER_URL` vs host `JUDGE0_URL` |
| `deployment/ec2/judge0.md` | How to install/start/verify Judge0 on EC2 |
| `deployment/ec2/check-judge0.sh` | Automated Judge0 dependency check |
| `deployment/ec2/health-check.sh` | Fail if `judge0_status` unhealthy |
| `deployment/ec2/README.md` | Clarify Judge0 is separate |
| `app/services/judge0_service.py` | Label compile sandbox TLE distinctly |
| `frontend/src/components/OutputPanel.jsx` | Distinguish compile TLE / engine unavailable |
| `frontend/src/pages/Compiler.jsx` | Clearer 503 / invalid runtime messages |

## 4. Configuration corrections (EC2 `.env.ec2`)

```bash
JUDGE0_DOCKER_URL=http://host.docker.internal:2358
JUDGE0_URL=http://127.0.0.1:2358
JUDGE0_API_KEY=<same as judge0.conf AUTHENTICATION_TOKEN>
```

Do **not** set `JUDGE0_DOCKER_URL=http://localhost:2358`.

## 5. Actual local test results

Local Judge0 **was** healthy during this investigation:

```text
GET /api/v1/health → judge0_status=healthy, languages_count=47
GET http://127.0.0.1:2358/ → HTTP 200
docker ps → judge0-v1131-server/workers/db/redis Up
```

Live execute check (this investigation, JWT `/api/v1/execute`, paced):

| Lang | Result |
|------|--------|
| Python 3.8.1 standard | Accepted, stdout contains `42` |
| JavaScript (Node 12) | Accepted, stdout contains `42` |
| C (Clang 7) | Accepted, stdout contains `42` |

Phase 15.20 developer smoke on `main` (`97447ed`) when Judge0 healthy: **28 passed / 0 failed**.

Phase 15.19 multi-lang (resource-constrained Judge0): Java/TS/Go/Rust/Kotlin can still hit **compilation time limit** — engine limit, not routing.

**EC2 live re-test was not executed from this workstation** (no SSH in this turn). Use §6–7 on the instance; do not treat EC2 as green until those commands pass.

## 6. Required EC2 deployment commands

```bash
cd /opt/btccode/compiler-backend   # adjust path
git pull --ff-only

# 1) Ensure Judge0 CE is running on 127.0.0.1:2358 (see deployment/ec2/judge0.md)
# 2) Fix .env.ec2 JUDGE0_DOCKER_URL (not localhost)

docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  build backend frontend

docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  up -d --force-recreate backend frontend proxy
```

## 7. Production staging verification commands

```bash
bash deployment/ec2/check-judge0.sh
bash deployment/ec2/health-check.sh

curl -sS http://127.0.0.1:8080/api/v1/health
# expect judge0_status=healthy

# JWT or API-key smoke
export BTCCODE_API_BASE=http://127.0.0.1:8080
python scripts/developer_api_smoke.py --base "$BTCCODE_API_BASE" --pace 6.5
python scripts/multi_language_execution_smoke.py --base "$BTCCODE_API_BASE" --pace 6.5
```

In Code Studio: run C/JS hello with **Python Standard / non-Enhanced**; confirm stdout. Run Enhanced Python separately to confirm it still works without Judge0.

## 8. Remaining blockers

1. **Judge0 must be installed/started on EC2** — app redeploy alone will not fix multi-language.
2. **Tiny instance / tight cgroup** may still produce Java `#6` compilation time limit after Judge0 is up — tune Judge0 carefully; do not disable sandbox.
3. **Do not expose Judge0 publicly.**
4. Untrusted public execution still requires independent isolation approval (Phase 14.2).
