"""btcCode Studio Python SDK."""

from btccode.async_client import AsyncBTCCode
from btccode.client import BTCCode
from btccode.exceptions import (
    AuthenticationError,
    BTCCodeError,
    CompilerUnavailableError,
    ForbiddenError,
    LanguageServerUnavailableError,
    NotFoundError,
    PackageInstallationError,
    PackageInstallError,
    PermissionError,
    QuotaExceededError,
    QuotaExhaustedError,
    RateLimitError,
    RequestTimeoutError,
    ResourceNotFoundError,
    TimeoutError,
    UnauthorizedError,
    UnexpectedResponseError,
    ValidationError,
)

__all__ = [
    "BTCCode",
    "AsyncBTCCode",
    "BTCCodeError",
    "AuthenticationError",
    "UnauthorizedError",
    "PermissionError",
    "ForbiddenError",
    "ValidationError",
    "ResourceNotFoundError",
    "NotFoundError",
    "RateLimitError",
    "QuotaExceededError",
    "QuotaExhaustedError",
    "PackageInstallationError",
    "PackageInstallError",
    "RequestTimeoutError",
    "TimeoutError",
    "CompilerUnavailableError",
    "LanguageServerUnavailableError",
    "UnexpectedResponseError",
]

__version__ = "0.1.0"
