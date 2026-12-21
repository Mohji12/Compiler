# Changelog

## 0.2.0 — 2026-12-22

- Add `runtimes()`, `health()`, and high-level `run()`
- Add `ExpiredKeyError` / `RevokedKeyError` / `UnsupportedOperationError`
- Exponential backoff with jitter; Retry-After on safe GETs
- Runtime id normalization for Enhanced Python
- Language aliases for C#, Ruby, Go, Enhanced Python
- Document that submission cancellation is not supported by the API
- Node 18+ ESM is the supported module format (TypeScript + Express/Next.js server-side)

## 0.1.0 — 2026-12-12

- Initial local TypeScript SDK
- Compiler, packages, projects, IntelliSense, usage
- Typed errors and AbortSignal support
- Optional IntelliSense WebSocket helper (server-side ticket + WS)
