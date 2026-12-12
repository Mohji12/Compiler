"""API key management endpoints for client administrators."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import CurrentUser, DbSession, require_client_role
from app.db.models import Client, ClientRole
from app.schemas.api_key import (
    ApiKeyCreateRequest,
    ApiKeyCreatedResponse,
    ApiKeyResponse,
    ApiKeyRotateRequest,
)
from app.services.api_key_service import (
    ApiKeyNotFoundError,
    create_api_key,
    list_api_keys,
    revoke_api_key,
    rotate_api_key,
)

router = APIRouter(prefix="/clients/{client_id}/api-keys", tags=["api-keys"])


def _to_response(api_key) -> ApiKeyResponse:
    return ApiKeyResponse(
        id=api_key.id,
        client_id=api_key.client_id,
        name=api_key.name,
        key_prefix=api_key.key_prefix,
        masked_key=api_key.masked_key,
        expires_at=api_key.expires_at,
        revoked_at=api_key.revoked_at,
        last_used_at=api_key.last_used_at,
        created_at=api_key.created_at,
        is_active=api_key.is_active,
    )


@router.post("", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_key(
    payload: ApiKeyCreateRequest,
    db: DbSession,
    current_user: CurrentUser,
    client: Client = Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN)),
):
    api_key, raw = create_api_key(
        db,
        client=client,
        user=current_user,
        name=payload.name,
        expires_at=payload.expires_at,
    )
    base = _to_response(api_key)
    return ApiKeyCreatedResponse(**base.model_dump(), api_key=raw)


@router.get("", response_model=List[ApiKeyResponse])
def list_keys(
    db: DbSession,
    client: Client = Depends(require_client_role(
        ClientRole.OWNER,
        ClientRole.ADMIN,
        ClientRole.DEVELOPER,
    )),
):
    return [_to_response(item) for item in list_api_keys(db, client.id)]


@router.post("/{api_key_id}/revoke", response_model=ApiKeyResponse)
def revoke_key(
    api_key_id: int,
    db: DbSession,
    current_user: CurrentUser,
    client: Client = Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN)),
):
    try:
        api_key = revoke_api_key(
            db,
            client=client,
            user=current_user,
            api_key_id=api_key_id,
        )
    except ApiKeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return _to_response(api_key)


@router.post("/{api_key_id}/rotate", response_model=ApiKeyCreatedResponse)
def rotate_key(
    api_key_id: int,
    payload: ApiKeyRotateRequest,
    db: DbSession,
    current_user: CurrentUser,
    client: Client = Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN)),
):
    try:
        api_key, raw = rotate_api_key(
            db,
            client=client,
            user=current_user,
            api_key_id=api_key_id,
            name=payload.name,
            expires_at=payload.expires_at,
        )
    except ApiKeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    base = _to_response(api_key)
    return ApiKeyCreatedResponse(**base.model_dump(), api_key=raw)
