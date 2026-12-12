# Language Compatibility Report

**Live execution status:** **BLOCKED** — Judge0 unhealthy (`languages_count=0`).

## Intended coverage (not executed live)

Hello World / stdin / errors / timeout for Python, JS, TS, Java, C/C++, C#, PHP, Go, Rust, Ruby, Kotlin.

## What was verified instead

- Developer execute path with **mocked** Judge0 responses in `tests/test_platform_developer.py` and related suites.
- Language ID aliases in SDKs (`python`→71, `javascript`→63, etc.) — client-side mapping only.

## Re-run when Judge0 is healthy

```bash
curl http://127.0.0.1:8000/api/v1/health
# expect judge0_status=healthy
# then: BTCCODE_API_KEY=... python examples/python-integration/main.py
```

**Do not claim multi-language live compatibility until Judge0 returns languages.**
