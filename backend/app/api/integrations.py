from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.user import User
from app.services.integration_service import (
    connect_provider,
    delete_connection,
    handle_oauth_callback,
    list_catalog,
    list_user_connections,
    test_connection,
)

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


class ConnectRequest(BaseModel):
    account_label: str = "default"
    credentials: dict[str, Any] | None = None


@router.get("")
async def get_integrations(current_user: User = Depends(get_current_user)) -> list[dict]:
    return list_catalog()


@router.get("/connections")
async def get_connections(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    return await list_user_connections(db, current_user.id)


@router.post("/{provider}/connect")
async def connect_integration(
    provider: str,
    payload: ConnectRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    body = payload or ConnectRequest()
    return await connect_provider(
        db,
        current_user.id,
        provider,
        account_label=body.account_label,
        credentials=body.credentials,
    )


@router.get("/{provider}/callback")
async def oauth_callback(
    provider: str,
    state: str = Query(...),
    code: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await handle_oauth_callback(db, current_user.id, provider, state, code)


@router.post("/connections/{connection_id}/test")
async def test_integration_connection(
    connection_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await test_connection(db, connection_id, current_user.id)


@router.delete("/connections/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_integration(
    connection_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_connection(db, connection_id, current_user.id)
