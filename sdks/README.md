# btcCode Studio SDKs

Local, unpublished packages for integrating with the FastAPI Developer APIs.

| Package | Path | Status |
|---------|------|--------|
| `btccode` (Python) | `sdks/python` | Local install only |
| `@btccode/sdk` (TypeScript/Node) | `sdks/javascript` | Local install only |
| `@btccode/react` (React editor) | `sdks/react` | Local install only |

**Not published** to PyPI or npm. Do not treat `pip install btccode` / `npm install @btccode/sdk` as public commands until publication succeeds.

All SDKs talk only to authenticated FastAPI endpoints (`/api/v1/developer/*`, packages, projects, intellisense). They never call Judge0 or Pyright directly.

See [docs/SDK.md](../docs/SDK.md) for full documentation.
