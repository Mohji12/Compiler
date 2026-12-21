"""btcCode Studio Python SDK."""

from btccode.async_client import AsyncBTCCode
from btccode.client import BTCCode
from btccode.exceptions import (
    AuthenticationError,
    BTCCodeError,
    CompilerUnavailableError,
    ExpiredKeyError,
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
    RevokedKeyError,
    TimeoutError,
    UnauthorizedError,
    UnexpectedResponseError,
    UnsupportedOperationError,
    ValidationError,
)

__all__ = [
    "BTCCode",
    "AsyncBTCCode",
    "BTCCodeError",
    "AuthenticationError",
    "UnauthorizedError",
    "ExpiredKeyError",
    "RevokedKeyError",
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
    "UnsupportedOperationError",
]

__version__ = "0.2.0"
