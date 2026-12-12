"""FastAPI dependencies for auth and API key validation."""

from dataclasses import dataclass
from typing import Annotated, Literal, Optional

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token, hash_api_key
from app.db.models import ApiKey, Client, ClientMember, ClientRole, User
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


@dataclass
class PlatformPrincipal:
    """Unified caller for studio JWT and external X-API-Key clients."""

    user: User
    client: Optional[Client]
    api_key: Optional[ApiKey]
    auth_mode: Literal["jwt", "api_key"]


def get_current_user(
    db: DbSession,
    credentials: Annotated[
        Optional[HTTPAuthorizationCredentials],
        Depends(bearer_scheme),
    ] = None,
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub", "0"))
    except (InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_super_admin(current_user: CurrentUser) -> User:
    """Require an authenticated Super Admin (backend-enforced)."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Admin privileges required",
        )
    return current_user


SuperAdmin = Annotated[User, Depends(get_current_super_admin)]


def require_client_role(*allowed_roles: ClientRole):
    """Dependency factory enforcing client membership roles."""

    def dependency(
        client_id: int,
        db: DbSession,
        current_user: CurrentUser,
    ) -> Client:
        client = db.get(Client, client_id)
        if client is None or not client.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Client not found",
            )

        if current_user.is_superuser:
            return client

        membership = db.scalar(
            select(ClientMember).where(
                ClientMember.client_id == client_id,
                ClientMember.user_id == current_user.id,
            )
        )
        if membership is None or membership.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient client permissions",
            )
        return client

    return dependency


def get_api_key_context(
    db: DbSession,
    x_api_key: Annotated[Optional[str], Header(alias="X-API-Key")] = None,
) -> tuple[Client, ApiKey]:
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header",
        )

    key_hash = hash_api_key(x_api_key)
    api_key = db.scalar(
        select(ApiKey)
        .options(joinedload(ApiKey.client))
        .where(ApiKey.key_hash == key_hash)
    )
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )
    if api_key.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key has been revoked",
        )
    if api_key.is_expired:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key has expired",
        )
    if api_key.client is None or not api_key.client.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Client is inactive",
        )

    return api_key.client, api_key


ApiKeyContext = Annotated[tuple[Client, ApiKey], Depends(get_api_key_context)]


def get_platform_principal(
    db: DbSession,
    credentials: Annotated[
        Optional[HTTPAuthorizationCredentials],
        Depends(bearer_scheme),
    ] = None,
    x_api_key: Annotated[Optional[str], Header(alias="X-API-Key")] = None,
) -> PlatformPrincipal:
    """
    Accept either Bearer JWT (studio/dashboard) or X-API-Key (external CaaS).
    API key callers act as the owning user of the client application.
    """
    if x_api_key:
        client, api_key = get_api_key_context(db, x_api_key=x_api_key)
        owner = db.get(User, client.owner_user_id)
        if owner is None or not owner.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Client owner account is inactive",
            )
        return PlatformPrincipal(
            user=owner,
            client=client,
            api_key=api_key,
            auth_mode="api_key",
        )

    user = get_current_user(db, credentials=credentials)
    return PlatformPrincipal(
        user=user,
        client=None,
        api_key=None,
        auth_mode="jwt",
    )


PlatformAuth = Annotated[PlatformPrincipal, Depends(get_platform_principal)]
