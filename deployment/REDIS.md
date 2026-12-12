# Application Redis

## Separation

- **Application Redis** (Compose `redis` / future managed Redis): rate limits, short-lived session metadata, job coordination.
- **Judge0 Redis**: owned exclusively by the Judge0 stack — never share connection strings, databases, or networks for queue data.

## Current application behavior

Phase 13/14: quotas and rate limits are primarily **database / in-process**. The staging Redis container is provisioned for forward compatibility. Do not assume Redis outages are silently ignored for quota correctness once Redis-backed limiters are enabled — fail closed or fall back to DB-backed counters.

## Persistence

| Data | Persistence needed? |
|------|---------------------|
| Rate-limit windows | No — regenerable |
| Short-lived LSP ticket metadata (if moved to Redis) | No — TTL |
| Package job coordination | Optional — DB remains source of truth |
| Quota counters | Prefer MySQL as source of truth |

Staging Redis uses `--appendonly no` and `volatile-lru` with `maxmemory 128mb`.

## Auth / exposure

- Require password (`REDIS_PASSWORD`)
- Do not publish Redis ports to the host
- Place on `btccode_data` internal network only
