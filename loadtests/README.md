# Load tests (Phase 15.22)

Locust-based API load testing for btcCode Studio.

## Safety rules

- Use **staging** credentials only (`BTCCODE_API_KEY`).
- Default progressive approval caps at **10 users**.
- Stages 25/50/100 require `LOCUST_APPROVE_STAGE=<user count>` after reviewing CPU/RAM/queues.
- Do **not** auto-run high load on EC2.
- POST execute is capped by `LOCUST_MAX_SUBMISSIONS`.
- Abort on high error rate / p95 / load-generator CPU-RAM (see `abort.py`).

## Install

```bash
pip install -r loadtests/requirements.txt
```

## Baseline (single client)

```bash
set BTCCODE_BASE_URL=http://127.0.0.1:8000
set BTCCODE_API_KEY=...
python loadtests/baseline_http.py
python loadtests/baseline_http.py --execute
```

## Progressive Locust

```bash
python loadtests/run_progressive.py --max-stage 1
set LOCUST_APPROVE_STAGE=10
python loadtests/run_progressive.py --max-stage 3
```

## Multilang latency (rate-limited)

```bash
python loadtests/multilang_latency.py
```

Reports land in `reports/loadtests/` (JSON / CSV / HTML for Locust).
