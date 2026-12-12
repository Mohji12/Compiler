# SDK Test Report

## Python (`sdks/python`)

- Unit tests (mocked HTTPX): **6 passed**
- Included in combined run totaling **84 passed** with backend tests
- Artifacts present: `reports/artifacts/btccode-0.1.0-py3-none-any.whl`, `.tar.gz`
- Live example against unhealthy Judge0: **blocked** for execute; auth/usage/projects still usable

## JavaScript (`sdks/javascript`)

- `npm test`: **4 passed**
- `tsc` build: pass
- Artifact: `reports/artifacts/btccode-sdk-0.1.0.tgz`

## React (`sdks/react`)

- `npm run build`: pass (Phase 12/13)
- Automated component tests: **none** (manual / example only)
- Artifact: `reports/artifacts/btccode-react-0.1.0.tgz`

## Publication

Not published to PyPI/npm (by design).
