from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.audit import AuditLog
from app.models.user import RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest


async def _record_audit(
    db: AsyncSession,
    *,
    user_id: UUID | None,
    action: str,
    ip: str | None = None,
    metadata: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            resource_type="user",
            resource_id=user_id,
            ip=ip,
            metadata_json=metadata or {},
            created_at=datetime.now(UTC),
        )
    )


async def register_user(
    db: AsyncSession,
    payload: RegisterRequest,
    *,
    ip: str | None = None,
) -> User:
    normalized_email = payload.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name.strip() if payload.full_name else None,
        timezone=payload.timezone or "UTC",
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await _record_audit(db, user_id=user.id, action="auth.register", ip=ip)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(
    db: AsyncSession,
    payload: LoginRequest,
    *,
    user_agent: str | None = None,
    ip: str | None = None,
) -> tuple[User, str, str]:
    normalized_email = payload.email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive.",
        )

    settings = get_settings()
    access_token = create_access_token(user_id=user.id, email=user.email)
    raw_refresh = generate_refresh_token()
    refresh_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        expires_at=datetime.now(UTC) + timedelta(days=settings.jwt_refresh_ttl_days),
        user_agent=user_agent[:512] if user_agent else None,
        ip=ip,
    )
    db.add(refresh_row)
    await _record_audit(db, user_id=user.id, action="auth.login", ip=ip)
    await db.commit()
    return user, access_token, raw_refresh


async def rotate_refresh_token(
    db: AsyncSession,
    raw_refresh: str,
    *,
    user_agent: str | None = None,
    ip: str | None = None,
) -> tuple[User, str, str]:
    token_hash = hash_token(raw_refresh)
    row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = datetime.now(UTC)
    expires_at = row.expires_at if row else None
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if not row or row.revoked_at is not None or (expires_at and expires_at <= now):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid or expired.",
        )

    user = await db.scalar(select(User).where(User.id == row.user_id))
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account unavailable.",
        )

    settings = get_settings()
    row.revoked_at = now
    new_raw = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(new_raw),
            expires_at=now + timedelta(days=settings.jwt_refresh_ttl_days),
            user_agent=user_agent[:512] if user_agent else None,
            ip=ip,
        )
    )
    await db.commit()
    access_token = create_access_token(user_id=user.id, email=user.email)
    return user, access_token, new_raw


async def revoke_refresh_token(db: AsyncSession, raw_refresh: str | None, *, ip: str | None = None) -> None:
    if not raw_refresh:
        return
    token_hash = hash_token(raw_refresh)
    row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if row and row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        await _record_audit(db, user_id=row.user_id, action="auth.logout", ip=ip)
        await db.commit()
