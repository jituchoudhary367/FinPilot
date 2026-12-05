"""Workspace-scoped financial metric observation ORM model."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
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


class FinancialMetric(Base):
    """Individual financial observation stored with exact decimal precision."""

    __tablename__ = "financial_metrics"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "company_id",
            "metric_code",
            "reporting_period_type",
            "period_start",
            "period_end",
            "source_id",
            name="uq_financial_metrics_identity",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_financial_metrics_ws_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "statement_id"],
            ["financial_statements.workspace_id", "financial_statements.id"],
            name="fk_financial_metrics_ws_statement",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_financial_metrics_ws_evidence",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "metric_type IN ('absolute', 'per_share', 'percentage', 'ratio', 'count', 'other')",
            name="valid_metric_type",
        ),
        CheckConstraint(
            "unit IN ('currency', 'shares', 'percent', 'ratio', "
            "'basis_points', 'units', 'thousands', 'millions', 'billions', 'index_points')",
            name="valid_unit",
        ),
        CheckConstraint(
            "reporting_period_type IN ('quarterly', 'half_yearly', 'annual', 'ttm')",
            name="valid_reporting_period_type",
        ),
        CheckConstraint("period_start <= period_end", name="valid_period_bounds"),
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
    company_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    statement_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    metric_code: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    metric_name: Mapped[str] = mapped_column(String(160), nullable=False)
    metric_type: Mapped[str] = mapped_column(String(24), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    original_value: Mapped[Decimal | None] = mapped_column(Numeric(24, 6), nullable=True)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    currency: Mapped[str | None] = mapped_column(
        String(10), ForeignKey("ref_currencies.code", ondelete="RESTRICT"), nullable=True
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    reporting_period_type: Mapped[str] = mapped_column(String(24), nullable=False)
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
