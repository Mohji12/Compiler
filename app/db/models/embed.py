"""Embeddable compiler configurations, allowed origins, and short-lived sessions."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow

if TYPE_CHECKING:
    from app.db.models.client import Client
    from app.db.models.user import User


class EmbedConfiguration(TimestampMixin, Base):
    __tablename__ = "embed_configurations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    public_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="Code Editor")
    theme: Mapped[str] = mapped_column(String(20), nullable=False, default="dark")
    accent_color: Mapped[str] = mapped_column(String(20), nullable=False, default="#3b82f6")
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    default_language_id: Mapped[int] = mapped_column(Integer, nullable=False, default=71)
    default_runtime_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    default_source_code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    allowed_language_ids: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    session_ttl_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=900)
    enable_stdin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    enable_output: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    enable_packages: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enable_intellisense: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    enable_branding: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    read_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    show_run_button: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    editor_height_px: Mapped[int] = mapped_column(Integer, nullable=False, default=420)
    font_size: Mapped[int] = mapped_column(Integer, nullable=False, default=14)
    daily_execution_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    client: Mapped["Client"] = relationship(back_populates="embed_configurations")
    origins: Mapped[List["EmbedAllowedOrigin"]] = relationship(
        back_populates="configuration",
        cascade="all, delete-orphan",
    )
    sessions: Mapped[List["EmbedSession"]] = relationship(
        back_populates="configuration",
        cascade="all, delete-orphan",
    )


class EmbedAllowedOrigin(TimestampMixin, Base):
    __tablename__ = "embed_allowed_origins"
    __table_args__ = (
        UniqueConstraint("configuration_id", "origin", name="uq_embed_origin_config"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    configuration_id: Mapped[int] = mapped_column(
        ForeignKey("embed_configurations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    origin: Mapped[str] = mapped_column(String(300), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_localhost: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    configuration: Mapped["EmbedConfiguration"] = relationship(back_populates="origins")


class EmbedSession(TimestampMixin, Base):
    __tablename__ = "embed_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    configuration_id: Mapped[int] = mapped_column(
        ForeignKey("embed_configurations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    authorized_origin: Mapped[str] = mapped_column(String(300), nullable=False)
    external_user_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    permissions: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)

    configuration: Mapped["EmbedConfiguration"] = relationship(back_populates="sessions")

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= utcnow()

    @property
    def is_active(self) -> bool:
        return not self.is_revoked and not self.is_expired
