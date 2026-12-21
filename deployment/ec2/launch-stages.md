# Controlled production launch stages (Phase 16)

Public untrusted code execution remains **disabled** until Judge0 / Enhanced / package isolation pass independent review (Phase 15.23 **NO-GO**).

| Stage | Audience | Controls |
|-------|----------|----------|
| **1 — Internal** | Team only | SG allowlist / VPN; `ENABLE_API_DOCS=false`; Enhanced off or private; low quotas |
| **2 — Invited** | Approved developers / client apps | Invite-only accounts or API keys; rate limits enforced; no open registration preferred |
| **3 — Limited beta** | Controlled cohort | Quotas tightened; monitoring + backups verified; multilang verified on staging |
| **4 — Public** | General availability | Requires security **GO**, sandbox approval, ACM/HTTPS, DR drill |

## Feature flags (env)

Documented in production env templates:

- `ENHANCED_PYTHON_ENABLED=false` until C3 closed  
- `ENABLE_API_DOCS=false`  
- Quotas: `DEFAULT_*_EXECUTION_LIMIT`, `DEFAULT_RATE_LIMIT_PER_MINUTE`  

## Exit criteria before Stage 4

- [ ] Custom domain + HTTPS verified  
- [ ] Production smoke green (execute + IntelliSense)  
- [ ] Judge0 private + healthy  
- [ ] Backups restored in isolated env  
- [ ] Phase 15.23 Critical findings closed or formally accepted with residual risk  
- [ ] Explicit written security approval  
