# Changelog

## 0.2.0 — 2026-12-22

- Add `runtimes()`, `health()`, and high-level `run()`
- Add `ExpiredKeyError` / `RevokedKeyError` / `UnsupportedOperationError`
- Callable `client.usage()` alias (plus `usage.get()` / `quota()`)
- Exponential backoff with jitter; Retry-After honored on safe GETs
- TLS verification enabled by default (`verify=True`)
- Language aliases for C#, Ruby, Go, Enhanced Python runtime ids
- Modular `LanguagesAPI` / `RuntimesAPI` resources
- Document that submission cancellation is not supported by the API

## 0.1.0 — 2026-12-12

- Initial local SDK: sync + async HTTPX clients
- Compiler, packages, projects, IntelliSense, usage APIs
- Typed Pydantic models and structured exceptions
- Bounded retries for safe GET requests only
