"""Authentication endpoints."""

from fastapi import APIRouter, HTTPException, Request, status

from app.config import settings
from app.core.deps import CurrentUser, DbSession
from app.core.rate_limit import rate_limiter
from app.logger import logger
from app.schemas.auth import (
    TokenResponse,
    UserActivationRequest,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import (
    EmailAlreadyRegisteredError,
    InactiveUserError,
    InvalidCredentialsError,
    authenticate_user,
    issue_access_token,
    register_user,
    set_user_active,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    # Prefer edge-provided IP when proxy is trusted; do not log raw credentials.
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _enforce_auth_rate_limits(request: Request, *, email: str, feature: str) -> None:
    ip = _client_ip(request)
    ip_limit = settings.auth_rate_limit_per_minute_ip
    email_limit = settings.auth_rate_limit_per_minute_email
    if not rate_limiter.allow_ip(ip, ip_limit, feature=f"{feature}_ip"):
        logger.warning("Auth rate limit exceeded feature=%s scope=ip", feature)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Try again later.",
            headers={"Retry-After": "60"},
        )
    if not rate_limiter.allow_email(email, email_limit, feature=f"{feature}_email"):
        logger.warning("Auth rate limit exceeded feature=%s scope=email", feature)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Try again later.",
            headers={"Retry-After": "60"},
        )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: UserRegisterRequest, request: Request, db: DbSession):
    _enforce_auth_rate_limits(request, email=payload.email, feature="auth_register")
    try:
        user = register_user(
            db,
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
        )
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, request: Request, db: DbSession):
    _enforce_auth_rate_limits(request, email=payload.email, feature="auth_login")
    try:
        user = authenticate_user(db, email=payload.email, password=payload.password)
    except InvalidCredentialsError as exc:
        logger.warning("Login failed: invalid credentials")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))
    except InactiveUserError as exc:
        logger.warning("Login failed: inactive account")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    return TokenResponse(access_token=issue_access_token(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: CurrentUser):
    return current_user


@router.patch("/me/activation", response_model=UserResponse)
def update_own_activation(
    payload: UserActivationRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    """Allow a user to deactivate their own account (or reactivate while still authenticated)."""
    return set_user_active(db, current_user, is_active=payload.is_active)
