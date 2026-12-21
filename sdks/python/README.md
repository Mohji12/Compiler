# btccode (Python SDK)

Local package for the btcCode Studio Developer API. **Not published to PyPI.**

Proposed registry name if publishing later: `btccode-sdk` (import remains `btccode`).

## Install (local)

```bash
pip install -e "sdks/python[dev]"
```

## Auth

```bash
set BTCCODE_API_KEY=btc_live_...
set BTCCODE_BASE_URL=http://127.0.0.1:8000
```

Never hardcode API keys. TLS verification is enabled by default.

## Quick start

```python
from btccode import BTCCode

with BTCCode() as client:
    result = client.run(language="python", source_code="print(40 + 2)")
    print(result.status, result.output)  # Accepted 42
    print(client.runtimes().default_runtime_id)
    print(client.usage().daily.remaining)
```

Async:

```python
from btccode import AsyncBTCCode

async with AsyncBTCCode() as client:
    usage = await client.usage()
    result = await client.run(language="python", source_code="print(1)")
```

## Features mapped to live APIs

- Compiler / runtimes: `/api/v1/developer/*`
- Packages / projects: `/api/v1/packages/*`, `/api/v1/projects/*`
- IntelliSense: `/api/v1/intellisense/*`
- Health: `/api/v1/health`

POST execute/install requests are **not** automatically retried (non-idempotent).
Submission cancellation is **not** supported by the API.

See `docs/SDK.md` and `docs/SDK_PUBLISHING.md`.
