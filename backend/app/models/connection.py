from datetime import datetime
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, LargeBinary, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

JSONType = JSON().with_variant(JSONB(), "postgresql")
StringListType = JSON().with_variant(ARRAY(String), "postgresql")


class UserConnection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_connections"
    __table_args__ = (UniqueConstraint("user_id", "provider", "account_label", name="uq_user_provider_account"),)

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    account_label: Mapped[str] = mapped_column(String(320), default="default", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="connected", nullable=False)
    credentials_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    scopes: Mapped[list[str] | None] = mapped_column(StringListType)
    extra_metadata: Mapped[dict] = mapped_column("metadata", JSONType, default=dict, nullable=False)
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
