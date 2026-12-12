# Python runtime compatibility report

## Profiles

| Profile | ID | Interpreter | Third-party packages | Backend |
|---------|-----|-------------|----------------------|---------|
| **Python Standard** | `python-standard` | Judge0 language **71** (Python 3.8.1) | **None** | Existing Judge0 (trusted local) |
| **Python Enhanced** | `python-enhanced` | **3.11.11** baked image | Fixed approved set | `enhanced-python` Compose service |

## Enhanced package pins (execution + analysis target)

Defined in `app/runtime/approved_python_packages.py` and
`enhanced-python-executor/requirements-runtime.txt`:

| Package | Version |
|---------|---------|
| numpy | 1.24.4 |
| pandas | 2.0.3 |
| scipy | 1.10.1 |
| matplotlib | 3.7.5 |
| scikit-learn | 1.3.2 |
| seaborn | 0.13.2 |
| sympy | 1.12 |
| biopython | 1.83 |
| pillow | 10.2.0 |
| requests | 2.31.0 |

## Isolation (Enhanced)

- Separate container on `compiler` network only (not published)
- Read-only root + read-only `/opt/runtime` site-packages
- Per-execution tmpfs workspace; automatic cleanup
- CPU / wall / memory / nproc / output / file size limits
- Cleared process environment (no app secrets / DB credentials)
- No Docker socket
- Optional `unshare --net` when permitted; otherwise container network only
- **Ordinary containers are not sufficient for public untrusted code** — production isolation review required

## Package status fields

| Status | Meaning |
|--------|---------|
| prepared / locked | In project manifest |
| available_for_analysis | Installed into project `.analysis-venv` |
| available_for_execution | Pin matches Enhanced baked set **and** Enhanced enabled |
| failed | Install/refresh failed |

Never mark a package fully installed for execution unless it is in the Enhanced runtime.

## API

```http
POST /api/v1/execute
{
  "language_id": 71,
  "source_code": "...",
  "stdin": "",
  "runtime_id": "python-enhanced",
  "project_id": 2
}
```

Omit `runtime_id` (or use `python-standard`) for Judge0. Incompatible project locks return HTTP 409 (no silent fallback).
