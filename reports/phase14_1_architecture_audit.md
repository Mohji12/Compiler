# Phase 14.1 — Runtime Architecture Audit

**Date:** 2026-12-12  
**Decision:** **(B) Separate isolated Enhanced Python executor** — keep Judge0 for Standard Python.

## Why not bake packages into the current Judge0 API/server

Judge0 executes inside isolate sandboxes on **workers**. Installing wheels on the Judge0 API container (or host) does **not** make them available inside submissions. A custom Judge0 language image is a valid future deployment shape, but it still requires a fixed wheel set and isolate review — functionally the same as a dedicated executor.

## Gap confirmed

| Layer | Packages |
|-------|----------|
| Analysis `.analysis-venv` | pip from lockfile (IntelliSense) |
| Judge0 language 71 | Stdlib only |
| Enhanced executor `/opt/runtime` | Fixed approved pins (execution) |

## Profiles

| ID | Backend | Python | Packages |
|----|---------|--------|----------|
| `python-standard` | Judge0 `:2358` via `host.docker.internal` | 3.8.1 | None |
| `python-enhanced` | `enhanced-python:8090` on `compiler` network | 3.11.11 | Approved pin set |

## Security posture (staging / trusted local)

- No public publish of Enhanced executor
- No Docker socket, no app secrets, read-only deps
- Resource limits + tmpfs workspaces
- **Not** approved for public untrusted code without separate sandbox review (gVisor/Firecracker/nsjail-class)

## Implementation map

- Executor: `enhanced-python-executor/`
- Pins: `app/runtime/approved_python_packages.py`
- Dispatch: `app/services/execution_dispatch.py`
- Client: `app/services/enhanced_python_service.py`
