# Performance Optimization Report

## Changes made with measurable intent

| Change | Before | After | Evidence |
|--------|--------|-------|----------|
| Request ID + duration logging middleware | No per-request timing in app logs | Logs `duration_ms` + `X-Request-ID` | Live header check |
| API key rotate test decoupled from Judge0 | Flaky 503 | Stable | pytest pass |
| Concurrent quota test mock race | Flaky under-count | Stable 5/3 split | pytest pass |

## Not optimized (needs measured baseline)

- Dashboard chart bundle size (CartesianChart ~397KB / ~113KB gzip observed in Vite build output)
- Language metadata caching
- Distributed rate limiting
- LSP session pooling across workers

## Rule followed

No caching or limit weakening that could leak tenants or bypass quotas.
