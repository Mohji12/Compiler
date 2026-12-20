# External client sample (Phase 15.20)

Minimal third-party web app that calls btcCode Studio as a Compiler-as-a-Service.

- Browser: language picker, source, stdin, Run, status, stdout/stderr, duration/memory.
- Backend: `server.py` holds `BTCCODE_API_KEY` and proxies allow-listed `/api/v1/developer/*` routes.
- The browser never receives the API key.

## Run (local staging)

```bash
# 1) Create an API key in the Developer Dashboard, or via JWT:
#    POST /api/v1/clients  then  POST /api/v1/clients/{id}/api-keys

set BTCCODE_API_KEY=btc_live_your_key_here
set BTCCODE_API_BASE=http://127.0.0.1:8080
python examples/external-client/server.py
```

Open `http://127.0.0.1:8791`.

## EC2 staging

```bash
export BTCCODE_API_KEY=btc_live_...
export BTCCODE_API_BASE=http://127.0.0.1:8080   # or SSH tunnel to the private API
python examples/external-client/server.py
```

Do not expose this proxy publicly with a production key without authn/authz in front of it.
