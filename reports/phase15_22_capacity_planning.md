# Capacity planning (Phase 15.22)

**Distinction:** measured = observed under Locust/baseline; estimated = engineering judgment only.

## Measured capacity

| Metric | Value |
|--------|-------|
| Max verified concurrent Locust users | **None this session** |
| Max verified executions / minute | Platform default **10/min/client** (config), not load-proven |
| Max verified active LSP sessions | Config **3/user**; not load-proven |
| Peak CPU/RAM under load | **Not collected** |

## Estimated (not verified)

Assumptions: healthy Judge0, Enhanced, MySQL, Redis; private staging; rate limits unchanged.

| Concurrent users (mixed read-heavy) | Rough estimate |
|-------------------------------------|----------------|
| 1–5 | Fits current 1-worker staging for **read** APIs |
| 10 | Possible if execute disabled or heavily capped |
| 25–100 | Needs more API workers **and** distributed rate limits + Judge0 workers; sync execute will dominate |
| 500 | Separate execution fleet + LB + Redis-backed quotas |
| 1000 | Multi-AZ / autoscaling execution pool; not current EC2 single-node |

## Vertical vs horizontal

- **Vertical:** more CPU/RAM helps Enhanced/Pyright; does not fix Judge0 queue alone.  
- **Horizontal:** preferred for API after rate limiter is Redis-backed; keep Judge0/Enhanced on dedicated hosts.  
- **Do not** raise `UVICORN_WORKERS` blindly while rate limits remain in-process.

## Next measurement plan

1. Bring staging healthy (`check-judge0.sh`).  
2. `baseline_http.py` + `run_progressive.py --max-stage 1`.  
3. Review `docker stats`; then stage 5/10.  
4. Only then set `LOCUST_APPROVE_STAGE=25` with operator approval.
