# SSL / HTTPS procedures (Phase 16)

**Do not issue certificates or open port 443 without domain confirmation and authorization.**

Prefer **AWS ACM on an Application Load Balancer**. On-host Let's Encrypt is a fallback when no ALB is used.

## Option A — ACM + ALB (recommended)

1. Request/validate ACM certificate for `compiler.xzintix.com` in the ALB region.
2. HTTPS listener :443 → target group → EC2 instance port **8080** (Compose `PROXY_BIND` remains loopback or private).
3. HTTP listener :80 → redirect to HTTPS.
4. Security group: ALB public 80/443; instance only allows ALB SG → 8080.
5. Set `PUBLIC_BASE_URL=https://compiler.xzintix.com` and matching `CORS_ORIGINS`.
6. Renewal: ACM renews automatically — monitor ACM expiry in CloudWatch/EventBridge.

### Rollback

- Detach HTTPS listener or revert target group to previous healthy targets.
- Keep Compose stack unchanged.

## Option B — Let's Encrypt on host (fallback)

Requires: DNS A record already pointing at this host, ports 80/443 reachable, domain ownership confirmed.

```bash
# Install certbot (Ubuntu) — run only when authorized
sudo apt-get update
sudo apt-get install -y certbot

# Standalone challenge (stop anything binding :80 temporarily) OR webroot
# Webroot example after mounting /var/www/certbot into proxy:
sudo certbot certonly --webroot -w /var/www/certbot \
  -d compiler.xzintix.com \
  --agree-tos -m ops@example.com --non-interactive

# Certs typically land in:
#   /etc/letsencrypt/live/compiler.xzintix.com/fullchain.pem
#   /etc/letsencrypt/live/compiler.xzintix.com/privkey.pem
```

Mount certs into the proxy container (see `deployment/nginx/https.conf.template` and `compose` notes in `nginx.md`). Enable HTTP→HTTPS redirect only after certs exist.

### Renewal

```bash
sudo certbot renew --dry-run
# cron / systemd timer ships with certbot
# After renew: docker compose ... exec proxy nginx -s reload
```

### Monitoring

- ACM: CloudWatch alarm on certificate expiry  
- Certbot: `certbot certificates` + calendar reminder ≤ 30 days  

### Rollback

1. Disable HTTPS server block / revert to HTTP loopback staging bind.  
2. Keep previous Compose env (`PUBLIC_BASE_URL` http staging).  
3. Do not delete Let's Encrypt archive without backup.

## Application checklist after HTTPS is live

- [ ] `curl -fsSI https://<domain>/healthz`  
- [ ] Frontend loads over HTTPS  
- [ ] API `/api/v1/health/live` over HTTPS  
- [ ] IntelliSense `wss://` ticket flow  
- [ ] SDK `BTCCODE_BASE_URL=https://<domain>`  
- [ ] HSTS only after confirmed stable (optional at ALB)  
