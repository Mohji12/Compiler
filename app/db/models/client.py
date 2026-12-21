"""Client applications and membership models."""

from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, Enum as SAEnum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.api_key import ApiKey
    from app.db.models.embed import EmbedConfiguration
    from app.db.models.submission import CodeSubmission, ExecutionLog
    from app.db.models.subscription import ClientSubscription
    from app.db.models.usage import ApiUsageCounter
    from app.db.models.user import User


class ClientRole(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    DEVELOPER = "developer"
    VIEWER = "viewer"


class Client(TimestampMixin, Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(140), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    daily_execution_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    monthly_execution_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rate_limit_per_minute: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    owner: Mapped["User"] = relationship(
        back_populates="owned_clients",
        foreign_keys=[owner_user_id],
    )
    members: Mapped[List["ClientMember"]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan",
    )
    api_keys: Mapped[List["ApiKey"]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan",
    )
    submissions: Mapped[List["CodeSubmission"]] = relationship(back_populates="client")
    execution_logs: Mapped[List["ExecutionLog"]] = relationship(back_populates="client")
    usage_counters: Mapped[List["ApiUsageCounter"]] = relationship(back_populates="client")
    subscriptions: Mapped[List["ClientSubscription"]] = relationship(back_populates="client")
    embed_configurations: Mapped[List["EmbedConfiguration"]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan",
    )


class ClientMember(TimestampMixin, Base):
    __tablename__ = "client_members"
    __table_args__ = (
        UniqueConstraint("client_id", "user_id", name="uq_client_members_client_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[ClientRole] = mapped_column(
        SAEnum(ClientRole, name="client_role", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=ClientRole.DEVELOPER,
    )

    client: Mapped["Client"] = relationship(back_populates="members")
    user: Mapped["User"] = relationship(back_populates="memberships")
