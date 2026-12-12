"""API usage counters for concurrency-safe quota enforcement."""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.client import Client


class ApiUsageCounter(TimestampMixin, Base):
    __tablename__ = "api_usage"
    __table_args__ = (
        UniqueConstraint(
            "client_id",
            "period_type",
            "period_key",
            name="uq_api_usage_client_period",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    period_type: Mapped[str] = mapped_column(String(16), nullable=False)  # day | month
    period_key: Mapped[str] = mapped_column(String(16), nullable=False)  # YYYY-MM-DD / YYYY-MM
    execution_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    intellisense_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    package_ops_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lsp_session_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    client: Mapped["Client"] = relationship(back_populates="usage_counters")
