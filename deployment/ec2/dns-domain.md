# Custom domain configuration (Phase 16)

**Do not modify DNS automatically.** Confirm domain ownership before pointing records at production.

## Proposed hostname

Configurable via environment (example only):

| Purpose | Example |
|---------|---------|
| Primary site | `compiler.xzintix.com` |
| Alternate | `studio.example.com` |

Single-domain architecture (recommended): browser talks to one origin; Nginx proxies `/` → frontend and `/api/` → backend. WebSockets use the same host (`wss://`).

## DNS records (operator-managed)

### Option A — Elastic IP on EC2 (no ALB)

| Type | Name | Value |
|------|------|-------|
| A | `compiler.xzintix.com` | `<Elastic IP>` |
| AAAA | optional | omit unless IPv6 |

### Option B — Application Load Balancer + ACM (preferred)

| Type | Name | Value |
|------|------|-------|
| A / ALIAS | `compiler.xzintix.com` | ALB DNS name |
| ACM | certificate for hostname (+ `www` if needed) | AWS Certificate Manager |

## Verification

```bash
# After DNS propagates (do not claim success until these pass)
dig +short compiler.xzintix.com
curl -fsSI https://compiler.xzintix.com/healthz
curl -fsS https://compiler.xzintix.com/api/v1/health/live
```

## Application URL settings

Set on the **deployment host** env file only (never commit secrets):

```bash
PUBLIC_BASE_URL=https://compiler.xzintix.com
CORS_ORIGINS=https://compiler.xzintix.com
# Frontend build uses relative VITE_API_BASE_URL=/api/v1 (same origin)
# LSP WebSocket derives wss:// from window.location
```

## WebSocket base URL

Clients should use:

```text
wss://compiler.xzintix.com/api/v1/intellisense/ws?ticket=...
```

Tickets remain short-lived and authenticated (`POST /api/v1/intellisense/ticket`).

## Staging vs production

| | Staging (current EC2 pattern) | Production (domain) |
|--|-------------------------------|---------------------|
| Bind | `127.0.0.1:8080` | ALB → instance, or host `:443` after TLS |
| URL | `http://127.0.0.1:8080` or SSH tunnel | `https://<domain>` |
| CORS | loopback | exact HTTPS origin |
| Docs | optional | `ENABLE_API_DOCS=false` by default |

Keep private staging access (loopback / SG) until production verification completes.
