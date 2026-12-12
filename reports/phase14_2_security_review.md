# Phase 14.2 — Execution Isolation Security Review

**Date:** 2026-12-13  
**Scope:** Standard Judge0 + Enhanced Python executor + app Compose stack  
**Method:** Configuration inspection, container inspect, trusted functional tests  
**Explicitly excluded:** Sandbox escape attempts, destructive attacks, AWS deployment

## Verdict

| Environment | Trusted private staging | Public untrusted production |
|-------------|-------------------------|-------------------------------|
| App containers (API/UI) | Suitable with SG hardening | Suitable behind ALB + secrets |
| Judge0 (unofficial local image) | Acceptable for **trusted** internal tests | **Not approved** |
| Enhanced Python (Compose sidecar) | Acceptable for **trusted** internal tests | **Not approved** as-is |

**Ordinary Docker isolation is not sufficient for arbitrary untrusted code.**  
**Production readiness for public execution: NOT claimed.**

---

## 1. Enhanced Python executor (`btccode-enhanced-python`)

### Verified controls

| Control | Evidence | Status |
|---------|----------|--------|
| Not publicly published | No host port mapping; `8090/tcp` internal only | Pass |
| Read-only root FS | `ReadonlyRootfs=true` | Pass |
| Caps dropped | `CapDrop=["ALL"]` | Pass |
| no-new-privileges | `SecurityOpt` includes `no-new-privileges:true` | Pass |
| Not privileged | `Privileged=false` | Pass |
| Resource limits | Memory 1.5Gi, CPUs 1.5, PIDs 128 | Pass |
| Tmpfs workspaces | `/tmp/workspaces`, `/tmp` tmpfs | Pass |
| No Docker socket | `/var/run/docker.sock` absent | Pass |
| No app DB/JWT/Redis secrets in env | Only runtime limit env vars + Python version | Pass |
| Baked deps read-only | `/opt/runtime` chmod a-w; packages pinned in `packages.txt` | Pass |
| Per-run cleanup | Temp dir removed after each execution | Pass |
| Wall / CPU / output limits | WALL=15s, CPU=5s, MAX_OUTPUT=64KiB (env) | Pass |
| Network namespace | `USE_UNSHARE_NET=1` best-effort; may be denied under dropped caps | Partial |

### Residual risks (Enhanced)

1. **No gVisor / Firecracker / nsjail** — process isolation is container + rlimits only.
2. **`unshare --net` often unavailable** without extra capabilities; container still has compiler-network egress path to peer services if misrouted.
3. **Shared baked site-packages** across tenants (read-only) — acceptable for allowlisted pins; not multi-tenant writable isolation of package sets.
4. **Unofficial/local threat model** — image supply chain / SBOM / CVE scan not completed in this phase.
5. **IMDS** — if host role is over-privileged, container breakout could reach metadata (mitigate with IMDSv2 + least-privilege roles).

### Required for public production

- Dedicated compiler VPC/host
- Stronger sandbox (gVisor or Firecracker microVM or Judge0 isolate with reviewed image)
- Default-deny egress for user code
- Independent penetration / isolation review
- Image digest pinning + CVE scanning
- No app Secrets Manager access from compiler IAM role

---

## 2. Standard Judge0 (`judge0-v1.13.1`)

### Verified controls

| Control | Evidence | Status |
|---------|----------|--------|
| API bind loopback | `127.0.0.1:2358` | Pass (local) |
| Network disabled for submissions | `ENABLE_NETWORK=false`, `ALLOW_ENABLE_NETWORK=false` | Pass |
| CPU / wall / memory limits | CPU 3–5s, wall 10–15s, memory 256000 KB | Pass |
| Additional files disabled | `ENABLE_ADDITIONAL_FILES=false` | Pass |
| Auth token required | API returns 401 without `X-Auth-Token` | Pass |
| Separate Redis/Postgres | Judge0 stack independent of app Redis/MySQL | Pass |

### Residual risks (Judge0)

1. **Workers/server run `privileged: true` + host cgroup** — required by this Judge0 deployment style; expands blast radius on the host.
2. **Unofficial image** (`mrkushalsm/judge0`) — not a production-approved provenance claim.
3. **Same-host co-tenancy** with app data volumes on single EC2 staging — acceptable only for private trusted use.
4. **No sandbox escape testing performed** (per policy).

### Required for public production

- Official/supported execution stack with isolate verified under load
- Separate compiler host; never privileged workers beside RDS credentials
- Private SG: Judge0 only from app SG
- Secrets rotation for Judge0 auth token

---

## 3. Application credential protection

| Check | Result |
|-------|--------|
| Enhanced container lacks `DB_*` / `JWT_*` / app Redis password | Pass |
| Backend holds DB/JWT/Judge0 key (expected) | Pass — must not mount into executor |
| Package-worker isolated from compiler network intent | Pass (deps/data networks) |
| Reports must not embed live secrets | Pass (this document redacts) |

---

## 4. Tenant isolation (current)

| Layer | Behavior |
|-------|----------|
| Auth | JWT / API keys; quotas logged |
| Analysis venv | Per `user_id` / `project_id` workspace |
| Enhanced execution | Shared read-only package set; ephemeral per-run workspace |
| Judge0 | Per-submission isolate (Judge0) |

**Gap:** Enhanced does not provide per-tenant writable dependency trees at execute time (by design — baked allowlist only).

---

## 5. Cloud metadata / host FS

| Check | Staging observation | Production requirement |
|-------|---------------------|------------------------|
| Host FS mounts into Enhanced | None (`Binds=null`) | Keep none |
| Docker socket | Absent | Keep absent |
| IMDS | Not validated on AWS yet | IMDSv2 required; compiler role minimal |

---

## 6. Conclusion

Private EC2 **staging** may proceed with loopback/VPN access and trusted operators.

**Public commercial execution remains blocked** until stronger sandboxing and an independent isolation review complete. Do not treat Phase 14.1 functional success as production isolation approval.

## 7. Operational note (staging host)

Analysis-env `pip install` for additional packages can fail with `No space left on device` on constrained Docker Desktop disks. This does **not** block Enhanced **execution** of baked packages; it only limits analysis IntelliSense until disk is freed.
