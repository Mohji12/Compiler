# Container Security Report (Phase 14)

## Controls applied

| Control | Backend | Frontend | Proxy | Language-server | Package-worker |
|---------|---------|----------|-------|-----------------|----------------|
| Non-root user | uid 10001 | nginx 101 | nginx 101 | uid 10002 | uid 10003 |
| no-new-privileges | yes | yes | yes | yes | yes |
| cap_drop ALL | yes | yes | yes (+ NET_BIND_SERVICE) | yes | yes |
| No privileged | yes | yes | yes | yes | yes |
| No Docker socket | yes | yes | yes | yes | yes |
| Read-only root FS | partial (tmp writable) | yes + /tmp tmpfs | yes + /tmp tmpfs | yes | /tmp tmpfs |
| Resource limits | CPU/mem | CPU/mem | CPU/mem | CPU/mem/pids | CPU/mem/pids |
| Secrets in image | none | none | none | none | none |
| Pinned base tags | python 3.11.11, node 22.14.0, nginx 1.27.4 | same | nginx 1.27.4 | node 22.14.0 | python 3.11.11 |

## Vulnerability scanning

- **Trivy:** not installed on the build host — scan not executed in Phase 14.
- **Docker Scout:** unavailable during the session.
- **Action for Phase 15:** install Trivy (or enable Docker Scout) and gate releases on Critical/High triage without automatic breaking upgrades.

```powershell
# Suggested when Trivy is available:
trivy image --severity HIGH,CRITICAL btccode/backend:0.1.0
trivy image --severity HIGH,CRITICAL btccode/frontend:0.1.0
trivy image --severity HIGH,CRITICAL btccode/language-server:0.1.0
trivy image --severity HIGH,CRITICAL btccode/package-worker:0.1.0
```

## Isolation disclaimer

Ordinary application Docker containers **do not** provide sufficient isolation for arbitrary untrusted user code execution. Judge0 / compiler workers remain a **separate security gate**. The local unofficial Judge0 image is not production-approved.

## Package worker isolation

- Installs only into project analysis venvs on shared `lsp_workspaces` volume
- Does not install into the FastAPI image layers
- Does not accept custom indexes / shell commands / Docker socket
- Catalogue validation remains in FastAPI; worker refreshes analysis environments from locked deps
