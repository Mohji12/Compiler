# Nginx on EC2

The Compose `proxy` service already ships Nginx (`deployment/nginx/`).

## Private staging

- Publish proxy as `${PROXY_BIND:-127.0.0.1:8080}:80`
- Prefer SSH tunnel / VPN / private ALB rather than `0.0.0.0:80`

```bash
ssh -L 8080:127.0.0.1:8080 ubuntu@<ec2-private-ip>
# then open http://127.0.0.1:8080 locally
```

## TLS

- Prefer ACM on an ALB in front of the instance
- Optional host Nginx TLS: see `deployment/nginx/https.conf.template` if present
- Terminate TLS at the edge; keep app containers on the private network

## WebSockets

LSP WebSocket path `/api/v1/lsp/ws` requires Upgrade headers (already configured in `deployment/nginx/default.conf`).

## API docs (Swagger / ReDoc)

Proxy routes `/docs`, `/redoc`, `/openapi.json`, and `/docs-assets/` to the backend.
Swagger UI / ReDoc load **same-origin** assets from `/docs-assets/` (no CDN), which
satisfies the edge CSP. Toggle with `ENABLE_API_DOCS` (staging default `true`,
production example `false`).
