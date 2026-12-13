"""
FastAPI application entry point for the compiler backend.
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import (
    get_redoc_html,
    get_swagger_ui_html,
    get_swagger_ui_oauth2_redirect_html,
)
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import router as v1_router
from app.config import settings
from app.logger import logger
from app.middleware.body_limit import BodySizeLimitMiddleware
from app.middleware.request_id import RequestIdMiddleware

# Ensure ORM models are registered with SQLAlchemy metadata.
import app.db.models  # noqa: F401

DOCS_ASSETS_DIR = Path(__file__).resolve().parent / "static" / "docs-assets"
DOCS_ASSETS_URL = "/docs-assets"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events."""
    logger.info("Starting Compiler Backend API")
    yield
    logger.info("Shutting down Compiler Backend API")


def _register_api_docs(app: FastAPI) -> None:
    """Serve Swagger UI / ReDoc from same-origin static assets (CSP-safe)."""
    if not DOCS_ASSETS_DIR.is_dir():
        logger.warning(
            "API docs enabled but assets missing at %s — run scripts/vendor_docs_assets.mjs",
            DOCS_ASSETS_DIR,
        )
        return

    app.mount(
        DOCS_ASSETS_URL,
        StaticFiles(directory=str(DOCS_ASSETS_DIR)),
        name="docs-assets",
    )

    oauth2_redirect = "/docs/oauth2-redirect"

    @app.get("/docs", include_in_schema=False)
    async def swagger_ui_html():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url or "/openapi.json",
            title=f"{app.title} - Swagger UI",
            oauth2_redirect_url=oauth2_redirect,
            swagger_js_url=f"{DOCS_ASSETS_URL}/swagger-ui-bundle.js",
            swagger_css_url=f"{DOCS_ASSETS_URL}/swagger-ui.css",
            swagger_favicon_url=f"{DOCS_ASSETS_URL}/favicon.png",
        )

    @app.get(oauth2_redirect, include_in_schema=False)
    async def swagger_ui_redirect():
        return get_swagger_ui_oauth2_redirect_html()

    @app.get("/redoc", include_in_schema=False)
    async def redoc_html():
        return get_redoc_html(
            openapi_url=app.openapi_url or "/openapi.json",
            title=f"{app.title} - ReDoc",
            redoc_js_url=f"{DOCS_ASSETS_URL}/redoc.standalone.js",
            redoc_favicon_url=f"{DOCS_ASSETS_URL}/favicon.png",
            with_google_fonts=False,
        )


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.

    Returns:
        Configured FastAPI application instance
    """
    docs_enabled = settings.enable_api_docs

    app = FastAPI(
        title=settings.app_title,
        version=settings.app_version,
        description=(
            "btcCode Studio Compiler-as-a-Service backend. "
            "Existing studio compiler endpoints remain available; "
            "developer APIs require X-API-Key authentication."
        ),
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )

    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(v1_router)

    if docs_enabled:
        _register_api_docs(app)
    else:

        async def docs_disabled():
            raise HTTPException(status_code=404, detail="API documentation is disabled")

        app.add_api_route("/docs", docs_disabled, methods=["GET"], include_in_schema=False)
        app.add_api_route("/redoc", docs_disabled, methods=["GET"], include_in_schema=False)
        app.add_api_route(
            "/docs/oauth2-redirect",
            docs_disabled,
            methods=["GET"],
            include_in_schema=False,
        )

    @app.get("/")
    async def root():
        """Root endpoint with API information."""
        payload = {
            "name": settings.app_title,
            "version": settings.app_version,
            "health": "/api/v1/health",
            "auth": "/api/v1/auth",
            "developer": "/api/v1/developer",
        }
        if docs_enabled:
            payload["docs"] = "/docs"
            payload["redoc"] = "/redoc"
        return payload

    return app


# Create app instance
app = create_app()
