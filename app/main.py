"""
FastAPI application entry point for the compiler backend.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as v1_router
from app.config import settings
from app.logger import logger
from app.middleware.body_limit import BodySizeLimitMiddleware
from app.middleware.request_id import RequestIdMiddleware

# Ensure ORM models are registered with SQLAlchemy metadata.
import app.db.models  # noqa: F401


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events."""
    logger.info("Starting Compiler Backend API")
    yield
    logger.info("Shutting down Compiler Backend API")


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.

    Returns:
        Configured FastAPI application instance
    """
    app = FastAPI(
        title=settings.app_title,
        version=settings.app_version,
        description=(
            "btcCode Studio Compiler-as-a-Service backend. "
            "Existing studio compiler endpoints remain available; "
            "developer APIs require X-API-Key authentication."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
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

    @app.get("/")
    async def root():
        """Root endpoint with API information."""
        return {
            "name": settings.app_title,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/api/v1/health",
            "auth": "/api/v1/auth",
            "developer": "/api/v1/developer",
        }

    return app


# Create app instance
app = create_app()
