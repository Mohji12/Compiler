# Security Assessment

**Date:** 2026-12-12  
**Tools run:** Bandit (`app/`), pip-audit (`requirements.txt`), npm audit (`frontend/`)  
**Manual review:** architecture notes

## Scanner results

| Tool | Result |
|------|--------|
| Bandit | **0** findings in `app/` |
| pip-audit | **pytest 8.3.4** → PYSEC-2026-1845 (dev/test dependency; not runtime API surface) |
| npm audit | **high:** `dompurify` (via monaco-editor); **moderate:** monaco-editor |

## Findings

### Critical
- None confirmed by scanners in application code.

### High
1. **Unofficial local Judge0** unsuitable for public untrusted execution — **Blocked for production** until isolation review.
2. **npm `dompurify` advisory** pulled by Monaco — remediation: upgrade `@monaco-editor/react` / monaco when compatible; do not force-break editor.

### Medium
1. **`GET /api/v1/submissions/{token}` unauthenticated** — anyone with Judge0 token can poll. Prefer auth or opaque short-lived platform IDs.
2. **In-process rate limiter** — bypassable/under-enforced under multi-worker deploy.
3. **CORS `allow_headers=["*"]` with credentials** — tighten to known headers in production.
4. **JWT secret default** in settings if `.env` unset — ensure production secret rotation.

### Low
1. Studio submission poll model differs from developer UUID model — documentation footgun.
2. Health endpoint exposes Judge0 health (acceptable) but must not grow secrets.

### Informational
1. SensitiveDataFilter redacts keywords in logs — good baseline; add structured request_id (done).
2. API keys hashed at rest; full key shown once — verified by tests.
3. No Redis/session store — reduces some CSRF cookie risks (Bearer/API key).

## Remediation status

| Item | Status |
|------|--------|
| Request correlation ID | **Fixed** (`X-Request-ID`) |
| API key rotate test Judge0 coupling | **Fixed** |
| Concurrent quota test race | **Fixed** |
| Judge0 production hardening | **Pending / Blocked** |
| Monaco/DOMPurify upgrade | **Pending** |
| Authenticate submission polling | **Pending** |

## Explicit non-actions

- No sandbox escape attempts
- No destructive DB tests on app data
- No breaking dependency upgrades applied automatically
