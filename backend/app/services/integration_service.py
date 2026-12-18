import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_credentials, encrypt_credentials
from app.integrations.adapters import INTEGRATION_ADAPTERS, get_adapter
from app.models.connection import UserConnection
from app.models.oauth import OAuthState


def list_catalog() -> list[dict]:
    return [
        {
            "provider_key": adapter.manifest.provider_key,
            "display_name": adapter.manifest.display_name,
            "auth_type": adapter.manifest.auth_type,
            "description": adapter.manifest.description,
            "supported_triggers": adapter.manifest.supported_triggers,
            "supported_actions": adapter.manifest.supported_actions,
            "config_fields": adapter.manifest.config_fields,
        }
        for adapter in INTEGRATION_ADAPTERS.values()
    ]


async def list_user_connections(db: AsyncSession, user_id: UUID) -> list[dict]:
    rows = (
        await db.scalars(
            select(UserConnection).where(UserConnection.user_id == user_id).order_by(UserConnection.created_at.desc())
        )
    ).all()
    # Never expose credentials_encrypted to frontend
    return [
        {
            "id": str(r.id),
            "provider": r.provider,
            "account_label": r.account_label,
            "status": r.status,
            "metadata": r.extra_metadata,
            "last_tested_at": r.last_tested_at.isoformat() if r.last_tested_at else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


async def connect_provider(
    db: AsyncSession,
    user_id: UUID,
    provider: str,
    *,
    account_label: str = "default",
    credentials: dict | None = None,
) -> dict:
    adapter = get_adapter(provider)
    if not adapter:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown integration '{provider}'.")

    # For OAuth2 providers without an explicit token in dev, initiate OAuth state OR create mock dev connection
    if adapter.manifest.auth_type == "oauth2" and not (credentials and credentials.get("access_token")) and not (credentials and credentials.get("mock")):
        state = secrets.token_urlsafe(32)
        db.add(
            OAuthState(
                user_id=user_id,
                provider=provider,
                state=state,
                expires_at=datetime.now(UTC) + timedelta(minutes=10),
            )
        )
        await db.commit()
        return {
            "status": "oauth_required",
            "provider": provider,
            "state": state,
            "authorization_url": f"/api/integrations/{provider}/callback?state={state}&code=mock_oauth_code",
        }

    creds_payload = credentials or {"mock": True}
    return await _upsert_connection(db, user_id, provider, account_label, creds_payload)


async def handle_oauth_callback(
    db: AsyncSession,
    user_id: UUID,
    provider: str,
    state: str,
    code: str,
) -> dict:
    oauth_row = await db.scalar(
        select(OAuthState).where(
            OAuthState.state == state,
            OAuthState.user_id == user_id,
            OAuthState.provider == provider,
        )
    )
    now = datetime.now(UTC)
    if not oauth_row:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth state.")
    exp = oauth_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    if exp <= now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OAuth state expired.")

    await db.delete(oauth_row)
    creds = {"mock": code == "mock_oauth_code", "access_token": f"token_{code}", "email": "connected@example.com"}
    return await _upsert_connection(db, user_id, provider, "default", creds)


async def test_connection(db: AsyncSession, connection_id: UUID, user_id: UUID) -> dict:
    row = await db.scalar(
        select(UserConnection).where(UserConnection.id == connection_id, UserConnection.user_id == user_id)
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found.")
    adapter = get_adapter(row.provider)
    if not adapter:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported provider.")

    creds = decrypt_credentials(row.credentials_encrypted)
    result = await adapter.test_connection(creds)
    row.last_tested_at = datetime.now(UTC)
    row.status = "connected" if result.get("ok") else "error"
    await db.commit()
    return result


async def delete_connection(db: AsyncSession, connection_id: UUID, user_id: UUID) -> None:
    row = await db.scalar(
        select(UserConnection).where(UserConnection.id == connection_id, UserConnection.user_id == user_id)
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found.")
    await db.delete(row)
    await db.commit()


async def get_decrypted_credentials_for_user(db: AsyncSession, user_id: UUID, provider: str) -> dict | None:
    row = await db.scalar(
        select(UserConnection).where(
            UserConnection.user_id == user_id,
            UserConnection.provider == provider,
            UserConnection.status == "connected",
        )
    )
    if not row:
        return None
    return decrypt_credentials(row.credentials_encrypted)


async def _upsert_connection(
    db: AsyncSession,
    user_id: UUID,
    provider: str,
    account_label: str,
    creds_payload: dict,
) -> dict:
    existing = await db.scalar(
        select(UserConnection).where(
            UserConnection.user_id == user_id,
            UserConnection.provider == provider,
            UserConnection.account_label == account_label,
        )
    )
    encrypted = encrypt_credentials(creds_payload)
    if existing:
        existing.credentials_encrypted = encrypted
        existing.status = "connected"
        existing.last_tested_at = datetime.now(UTC)
        row = existing
    else:
        row = UserConnection(
            user_id=user_id,
            provider=provider,
            account_label=account_label,
            status="connected",
            credentials_encrypted=encrypted,
            extra_metadata={"mode": "mock" if creds_payload.get("mock") else "live"},
            last_tested_at=datetime.now(UTC),
        )
        db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        "id": str(row.id),
        "provider": row.provider,
        "account_label": row.account_label,
        "status": row.status,
    }
