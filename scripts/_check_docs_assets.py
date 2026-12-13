"""Smoke-check same-origin Swagger/ReDoc assets (no CDN)."""
from fastapi.testclient import TestClient

from app.main import app

routes = sorted(p for p in (getattr(r, "path", None) for r in app.routes) if p)
print("doc routes:", [p for p in routes if ("doc" in p or "openapi" in p or "redoc" in p)])

client = TestClient(app)
paths = [
    "/docs",
    "/redoc",
    "/openapi.json",
    "/docs-assets/swagger-ui-bundle.js",
    "/docs-assets/swagger-ui.css",
    "/docs-assets/favicon.png",
    "/docs-assets/redoc.standalone.js",
    "/docs/oauth2-redirect",
]
for path in paths:
    response = client.get(path)
    text = response.text
    cdn = any(
        marker in text
        for marker in ("cdn.jsdelivr", "unpkg.com", "fonts.googleapis", "fastapi.tiangolo.com")
    )
    print(
        f"{path} -> {response.status_code} cdn={cdn} "
        f"ct={response.headers.get('content-type', '')[:48]}"
    )
    if path in {"/docs", "/redoc"} and response.status_code == 200:
        assert "/docs-assets/" in text, f"{path} missing /docs-assets/ refs"
        assert not cdn, f"{path} still references CDN"
print("OK")
