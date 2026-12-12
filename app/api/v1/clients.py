"""Client application management endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import CurrentUser, DbSession, require_client_role
from app.db.models import Client, ClientRole
from app.schemas.client import ClientCreateRequest, ClientResponse
from app.services.client_service import create_client, get_client_for_user, list_user_clients

router = APIRouter(prefix="/clients", tags=["clients"])


@router.post("", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
def create_client_endpoint(
    payload: ClientCreateRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    client = create_client(
        db,
        owner=current_user,
        name=payload.name,
        description=payload.description,
        slug=payload.slug,
    )
    return client


@router.get("", response_model=List[ClientResponse])
def list_clients(db: DbSession, current_user: CurrentUser):
    return list_user_clients(db, current_user)


@router.get("/{client_id}", response_model=ClientResponse)
def get_client(client_id: int, db: DbSession, current_user: CurrentUser):
    client = get_client_for_user(db, current_user, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    return client


@router.patch(
    "/{client_id}/activation",
    response_model=ClientResponse,
)
def set_client_activation(
    client_id: int,
    is_active: bool,
    db: DbSession,
    client: Client = Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN)),
):
    client.is_active = is_active
    db.add(client)
    db.commit()
    db.refresh(client)
    return client
