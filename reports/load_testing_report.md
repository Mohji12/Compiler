# Load Testing Report (Phase 15.22)

## Automated execution this phase

| Test | Status |
|------|--------|
| Locust progressive stage 1+ | **Not executed against a live target** (local API unreachable at probe time) |
| Baseline HTTP (`baseline_http.py`) | Ran → **target_unreachable** (see `reports/loadtests/baseline_http_latest.json` if present) |
| Multilang latency | **Not executed** (requires live API + key) |
| Enhanced / NumPy / Pandas load | **Not executed** |
| IntelliSense multi-session load | **Not executed** |
| EC2 high concurrency (25/50/100) | **Not executed** (requires explicit `LOCUST_APPROVE_STAGE` + healthy Judge0) |

## Framework artifacts

- `loadtests/locustfile.py` — health, languages, runtimes, usage, packages, execute, submit+poll, optional multilang/enhanced/intellisense
- `loadtests/run_progressive.py` — stages 1→100 with approval gate
- `loadtests/abort.py` — error rate / p95 / loadgen CPU-RAM abort
- `loadtests/baseline_http.py` — single-client latency stats
- `loadtests/multilang_latency.py` — language-wise probe with blockers
- `loadtests/report.py` — JSON / CSV / HTML writers
- `deployment/ec2/performance.md` — EC2 ops commands
- `monitoring/` — private Prometheus/Grafana placeholders

## Safe commands

```bash
pip install -r loadtests/requirements.txt
set BTCCODE_API_KEY=...
set BTCCODE_BASE_URL=http://127.0.0.1:8000
python loadtests/baseline_http.py
python loadtests/run_progressive.py --max-stage 1
```

## Measured metrics

**None from a successful live run in this session.** Do not invent RPS/latency/capacity numbers.

## Maximum verified sustainable workload

**Not established.** Prior phases also did not complete Locust against staging.
