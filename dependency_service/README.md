# Isolated dependency preparation service (scaffold)

This directory is **separate from the FastAPI application runtime**.

## Purpose

- Resolve approved package versions
- Fetch manylinux binary wheels from PyPI only
- Verify hashes
- Populate a disk cache under `DEPENDENCY_CACHE_ROOT`
- Never receive application DB passwords, JWT secrets, or Judge0 tokens

## Status

**Not production-ready.** The platform currently:

- Maintains an approved catalogue and project lockfiles via FastAPI
- Does **not** execute `pip install` inside FastAPI or Judge0
- Keeps enhanced Python execution disabled (`python-with-libs` runtime `execution_enabled=false`)

## Hard rules

- No arbitrary URLs / git / local paths
- No custom package indexes
- No source builds in v1
- No Docker socket access
- Resource limits + timeouts required before enabling

See `docs/PYTHON_RUNTIME_COMPATIBILITY.md`.
