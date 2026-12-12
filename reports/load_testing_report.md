# Load Testing Report

## Automated execution this phase

**Not run** at multi-user scale (operator safety rule). Locust scenarios prepared only.

## Artifact

- `loadtests/locustfile.py` — health, languages, usage, execute, package search

## Safe baseline command (manual)

```bash
pip install locust
set BTCCODE_API_KEY=...
locust -f loadtests/locustfile.py --host http://127.0.0.1:8000 --users 5 --spawn-rate 1 --run-time 2m --headless
```

Stop if error rate > 5%, p95 > 5s, or Judge0/queue saturation.

## Higher concurrency

25/50/100 users require **explicit operator approval** and healthy Judge0 + DB capacity. Not executed in Phase 13.

## Measured metrics

None yet (no Locust run performed). Do not invent RPS/latency numbers.
