# Phase 15.22 — Performance Architecture Audit

Source: codebase inspection (no load numbers fabricated).

## Key configuration

| Area | Effective values | Path |
|------|------------------|------|
| Uvicorn workers | Staging/default **1**; prod example **2** (`UVICORN_WORKERS`) | `Dockerfile`, `compose*.yaml`, `deployment/ec2/env.ec2.staging.example` |
| DB pool | **10** + overflow **20**, recycle 3600s, pre-ping | `app/config.py`, `app/db/session.py` |
| Rate limits | Exec **10/min** in-process (not Redis); IntelliSense 60/min; package ops 20/min | `app/core/rate_limit.py` |
| Redis | Staging **128MB** volatile-lru; **not used** for app rate limits/queues | `compose.staging.yaml` |
| Execution concurrency | **No app-level semaphore**; Judge0 429 mapped | services |
| Judge0 poll | timeout **30s**, interval **1.0s** | settings / judge0_service |
| Enhanced Python | wall **15s**, CPU **5s**, RAM **512MiB**, nproc **32** | compose + runner |
| LSP | max **3** sessions/user (hardcoded); ticket TTL **120s**; **no idle reaper** | `lsp_service.py` |
| Nginx | API read **60s**; `/api/` WS **3600s**; body **512k** | `deployment/nginx/` |
| Docker caps | backend **1.5 CPU / 1536M** (prod 2/2048); enhanced 1.5/1536 | compose |
| Frontend | sync `POST /execute`; axios **45s**; health poll **30s** | Compiler.jsx / apiClient |
| SDK retries | max **2**, GET/HEAD only, jittered backoff | `sdks/*` |

## Bottlenecks (pre-benchmark hypotheses)

1. Single/low uvicorn workers + sync execute hold time (Judge0 poll / Enhanced wall).
2. In-process rate limiter incorrect under multi-worker.
3. No application execution concurrency gate → queue stampede risk.
4. LSP sessions in-process, no idle cleanup; not shared across workers.
5. Redis present but unused for distributed limits / queues.
6. No Prometheus `/metrics` — only health + request duration logs.
7. Frontend sync execute vs async submit+poll.

## Optimizations deferred

No worker-count or limit changes applied in Phase 15.22 without measured baselines.
Recommended after evidence: distributed rate limits, execution semaphore, language cache, LSP idle TTL, optional async IDE poll.
