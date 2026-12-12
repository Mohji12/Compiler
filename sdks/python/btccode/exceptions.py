"""Public exception aliases for the Phase 12 SDK surface."""

from btccode.errors import (
    AuthenticationError,
    BTCCodeError,
    CompilerUnavailableError,
    ForbiddenError,
    LanguageServerUnavailableError,
    NotFoundError,
    PackageInstallError,
    QuotaExhaustedError,
    RateLimitError,
    TimeoutError,
    UnauthorizedError,
    UnexpectedResponseError,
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
    "raise_for_status",
]
