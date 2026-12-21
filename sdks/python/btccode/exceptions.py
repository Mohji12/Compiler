"""Public exception aliases for the Phase 12 SDK surface."""

from btccode.errors import (
    AuthenticationError,
    BTCCodeError,
    CompilerUnavailableError,
    ExpiredKeyError,
    ForbiddenError,
    LanguageServerUnavailableError,
    NotFoundError,
    PackageInstallError,
    QuotaExhaustedError,
    RateLimitError,
    RevokedKeyError,
    TimeoutError,
    UnauthorizedError,
    UnexpectedResponseError,
    UnsupportedOperationError,
    ValidationError,
    raise_for_status,
)

# Spec aliases
PermissionError = ForbiddenError
ResourceNotFoundError = NotFoundError
QuotaExceededError = QuotaExhaustedError
RequestTimeoutError = TimeoutError
PackageInstallationError = PackageInstallError

__all__ = [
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
    "RequestTimeoutError",
    "TimeoutError",
    "CompilerUnavailableError",
    "PackageInstallationError",
    "PackageInstallError",
    "LanguageServerUnavailableError",
    "UnexpectedResponseError",
    "UnsupportedOperationError",
    "raise_for_status",
]
