# Phase 17 embed sample applications

Use **staging / local API keys only**. Never commit production credentials.

| App | Port | Purpose |
|-----|------|---------|
| `examples/embed-lms` | 5101 | Authorized university LMS (FastAPI) |
| `examples/embed-client` | 5102 | Authorized partner site (Node) |
| `examples/embed-unauthorized` | 5103 | Unauthorized domain rejection UI |

## Setup

1. In Developer Dashboard → Embed Manager, create a configuration.
2. Add origins:
   - `http://127.0.0.1:5101`
   - `http://127.0.0.1:5102`
3. Do **not** add `http://127.0.0.1:5103`.
4. Copy `public_id` and a developer API key into env vars for LMS/client demos.

```powershell
$env:BTCCODE_API_BASE="http://127.0.0.1:8080/api/v1"
$env:BTCCODE_API_KEY="btc_live_STAGING_ONLY"
$env:EMBED_PUBLIC_ID="emb_..."
$env:STUDIO_ORIGIN="http://127.0.0.1:8080"

# LMS
$env:LMS_ORIGIN="http://127.0.0.1:5101"
python examples/embed-lms/server.py

# Partner
$env:CLIENT_ORIGIN="http://127.0.0.1:5102"
node examples/embed-client/server.mjs

# Unauthorized
node examples/embed-unauthorized/server.mjs
```

Expected:

- LMS + partner: session created, iframe Ready, Run Code works when engines are up.
- Unauthorized: no session from backend for that origin; bare iframe shows missing/unauthorized session.
