# Enhanced Python Executor

Isolated trusted-local Python runtime with a **fixed**, security-reviewed package set.

## What it is

- Separate Compose service on the `compiler` network (not published publicly)
- Python **3.11.11** with pinned wheels baked into `/opt/runtime` (read-only)
- Per-execution temp workspace on tmpfs, rlimits, optional `unshare --net`
- No Docker socket, no app DB credentials, no FastAPI secrets

## What it is not

- Not a production approval for **untrusted** public code
- Not dynamic `pip install` per request
- Not a replacement for gVisor / Firecracker / dedicated isolate review

## API (internal)

- `GET /health`
- `GET /runtime`
- `POST /execute` `{ "source_code": "...", "stdin": "" }`

## Build

```powershell
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging build enhanced-python
```
