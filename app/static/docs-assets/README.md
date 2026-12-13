# API documentation static assets (same-origin)

Pinned, vendored UI bundles for Swagger UI and ReDoc. Served at `/docs-assets/`
so staging/production CSP (`script-src 'self'`, `style-src 'self'`) can load
docs without CDN hosts.

| Package | Version | Primary files |
|---------|---------|---------------|
| `swagger-ui-dist` | 5.18.2 | `swagger-ui-bundle.js`, `swagger-ui.css`, `favicon.png` |
| `redoc` | 2.4.0 | `redoc.standalone.js` |

Licenses: `SWAGGER_UI_LICENSE`, `SWAGGER_UI_NOTICE`, `REDOC_LICENSE`.

Refresh with:

```powershell
node scripts/vendor_docs_assets.mjs
```
