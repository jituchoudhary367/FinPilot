"""Workspace-scoped market data observation ORM model."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MarketData(Base):
    """Normalized OHLCV market observation for a security in a workspace."""

    __tablename__ = "market_data"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "security_id",
            "observation_timestamp",
            "data_frequency",
            "source_id",
            name="uq_market_data_identity",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "security_id"],
            ["securities.workspace_id", "securities.id"],
            name="fk_market_data_ws_security",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_market_data_ws_evidence",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "data_frequency IN ('intraday_1m', 'intraday_5m', 'intraday_15m', "
            "'intraday_1h', 'daily', 'weekly', 'monthly')",
            name="valid_data_frequency",
        ),
        CheckConstraint(
            "open_price >= 0 AND high_price >= 0 AND low_price >= 0 AND close_price >= 0",
            name="non_negative_prices",
        ),
        CheckConstraint(
            "adjusted_close IS NULL OR adjusted_close >= 0",
            name="non_negative_adjusted_close",
        ),
        CheckConstraint(
            "volume IS NULL OR volume >= 0",
            name="non_negative_volume",
        ),
        CheckConstraint(
            "low_price <= high_price AND low_price <= open_price AND open_price <= high_price "
            "AND low_price <= close_price AND close_price <= high_price",
            name="consistent_ohlc_bounds",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    security_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    observation_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    open_price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    high_price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    low_price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    close_price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    adjusted_close: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    volume: Mapped[Decimal | None] = mapped_column(Numeric(24, 4), nullable=True)
    currency: Mapped[str] = mapped_column(
        String(10), ForeignKey("ref_currencies.code", ondelete="RESTRICT"), nullable=False
    )
    data_frequency: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    evidence_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
