"""Workspace-scoped tradable security ORM model."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Security(Base):
    """Tradable financial instrument belonging to a company inside the same workspace."""

    __tablename__ = "securities"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_securities_ws_id"),
        UniqueConstraint(
            "workspace_id", "ticker", "exchange", name="uq_securities_ws_ticker_exchange"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_securities_ws_company",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "security_type IN ("
            "'equity', 'etf', 'bond', 'adr', 'preferred_stock', 'index', 'other'"
            ")",
            name="valid_security_type",
        ),
        CheckConstraint(
            "status IN ('active', 'suspended', 'delisted')",
            name="valid_status",
        ),
        Index(
            "ix_securities_ws_isin_unique",
            "workspace_id",
            "isin",
            unique=True,
            postgresql_where=text("isin IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    company_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    ticker: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    exchange: Mapped[str] = mapped_column(
        String(24), ForeignKey("ref_exchanges.code", ondelete="RESTRICT"), nullable=False
    )
    isin: Mapped[str | None] = mapped_column(String(12), nullable=True)
    currency: Mapped[str] = mapped_column(
        String(10), ForeignKey("ref_currencies.code", ondelete="RESTRICT"), nullable=False
    )
    security_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default=text("'active'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=func.now(),
    )
