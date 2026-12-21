# SDK publishing instructions (manual approval required)

**Do not publish to PyPI or npm without explicit written approval.**

## Python (`btccode` / proposed `btccode-sdk`)

```bash
cd sdks/python
pip install -e ".[dev]" build twine
pytest tests -q
python -m build
# Inspect dist/*.whl and dist/*.tar.gz
# twine check dist/*
# ONLY after approval:
# twine upload dist/*
```

If the `btccode` name is unavailable on PyPI, rename `project.name` in `pyproject.toml` to `btccode-sdk` (import package stays `btccode`).

## JavaScript / TypeScript (`@btccode/sdk`)

Requires ownership of the `@btccode` npm scope.

```bash
cd sdks/javascript
npm ci
npm run lint
npm test
npm run build
npm pack
# Inspect btccode-sdk-*.tgz
# ONLY after approval and scope access:
# npm publish --access public
```

Set `"private": false` before publishing.

## Secrets

Use GitHub Secrets for staging keys (`BTCCODE_STAGING_API_KEY`, `BTCCODE_STAGING_BASE_URL`).
Never commit credentials. CI does not auto-publish.
