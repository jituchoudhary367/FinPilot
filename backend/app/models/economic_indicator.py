"""Workspace-scoped macroeconomic indicator observation ORM model."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EconomicIndicator(Base):
    """Macroeconomic observation preserving revision history and provenance."""

    __tablename__ = "economic_indicators"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "indicator_code",
            "geographic_scope",
            "country_code",
            "observation_period",
            "frequency",
            "revision_number",
            "source_id",
            name="uq_economic_indicators_revision",
            postgresql_nulls_not_distinct=True,
        ),
        ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_economic_indicators_ws_evidence",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "geographic_scope IN ('country', 'regional', 'global', 'supranational')",
            name="valid_geographic_scope",
        ),
        CheckConstraint(
            "frequency IN ('daily', 'weekly', 'monthly', 'quarterly', 'annual')",
            name="valid_frequency",
        ),
        CheckConstraint(
            "unit IN ('currency', 'shares', 'percent', 'ratio', "
            "'basis_points', 'units', 'thousands', 'millions', 'billions', 'index_points')",
            name="valid_unit",
        ),
        CheckConstraint(
            "period_start IS NULL OR period_end IS NULL OR period_start <= period_end",
            name="valid_period_bounds",
        ),
        CheckConstraint("revision_number >= 1", name="positive_revision"),
        CheckConstraint(
            "unit <> 'currency' OR currency IS NOT NULL",
            name="currency_required_for_currency_unit",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    indicator_code: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    indicator_name: Mapped[str] = mapped_column(String(180), nullable=False)
    country_code: Mapped[str | None] = mapped_column(
        String(16), ForeignKey("ref_countries.code", ondelete="RESTRICT"), index=True, nullable=True
    )
    geographic_scope: Mapped[str] = mapped_column(String(24), nullable=False)
    observation_period: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    value: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    currency: Mapped[str | None] = mapped_column(
        String(10), ForeignKey("ref_currencies.code", ondelete="RESTRICT"), nullable=True
    )
    frequency: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    revision_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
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
