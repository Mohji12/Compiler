"""
Entry point for running the compiler backend server.
"""
import uvicorn

from app.config import settings
from app.logger import logger


def main():
    """Start the Uvicorn server."""
    logger.info(f"Starting {settings.app_title} v{settings.app_version}")
    logger.info(f"Judge0 URL: {settings.judge0_url}")
    logger.info(f"Polling timeout: {settings.polling_timeout}s")
    logger.info(f"Polling interval: {settings.polling_interval}s")

    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
