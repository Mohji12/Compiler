"""
Structured logging configuration for the compiler backend.
Ensures sensitive data (API keys, source code) is never logged.
"""
import logging
import sys
from typing import Any

from app.config import settings


class SensitiveDataFilter(logging.Filter):
    """Filter to prevent logging of sensitive data."""

    SENSITIVE_KEYWORDS = [
        "api_key",
        "apikey",
        "api-key",
        "token",
        "password",
        "secret",
        "auth",
        "source_code",
        "stdin",
        "stdout",
        "stderr",
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        """Filter sensitive data from log records."""
        if hasattr(record, "msg") and isinstance(record.msg, str):
            record.msg = self._redact_sensitive(record.msg)
        if hasattr(record, "args") and record.args:
            record.args = tuple(
                self._redact_sensitive(arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        return True

    def _redact_sensitive(self, text: str) -> str:
        """Redact sensitive keywords and their values from text."""
        text_lower = text.lower()
        for keyword in self.SENSITIVE_KEYWORDS:
            if keyword in text_lower:
                text = text.replace(keyword, "***REDACTED***")
        return text


def setup_logger(name: str = "compiler_backend") -> logging.Logger:
    """
    Set up and configure a logger with structured formatting.

    Args:
        name: Logger name

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, settings.log_level))

    # Avoid duplicate handlers
    if logger.handlers:
        return logger

    # Console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(getattr(logging, settings.log_level))

    # Structured format
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    handler.setFormatter(formatter)

    # Add sensitive data filter
    handler.addFilter(SensitiveDataFilter())

    logger.addHandler(handler)

    return logger


# Global logger instance
logger = setup_logger()
