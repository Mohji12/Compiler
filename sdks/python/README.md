# btccode (Python SDK)

Local package for the btcCode Studio Developer API. **Not published to PyPI.**

## Install (local)

```bash
pip install -e sdks/python
```

## Auth

```bash
set BTCCODE_API_KEY=btc_live_...
set BTCCODE_BASE_URL=http://127.0.0.1:8000
```

Never hardcode API keys.

## Quick start

```python
from btccode import BTCCode

with BTCCode() as client:
    result = client.execute(language_id=71, source_code="print(40 + 2)")
    print(result.output)  # 42
    # Compilation/runtime errors appear in result.error / result.compile_output
```

Async:

```python
from btccode import AsyncBTCCode

async with AsyncBTCCode() as client:
    usage = await client.usage()
```

## Features mapped to live APIs

- Compiler: `/api/v1/developer/*`
- Packages / projects: `/api/v1/packages/*`, `/api/v1/projects/*`
- IntelliSense: `/api/v1/intellisense/*`

POST execute/install requests are **not** automatically retried (non-idempotent).
