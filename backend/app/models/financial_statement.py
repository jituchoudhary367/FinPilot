"""Workspace-scoped normalized financial statement ORM model."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FinancialStatement(Base):
    """Normalized financial statement header bound to a workspace company and source."""

    __tablename__ = "financial_statements"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_financial_statements_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "company_id",
            "statement_type",
            "reporting_period_type",
            "fiscal_year",
            "period_start",
            "period_end",
            "source_id",
            name="uq_financial_statements_identity",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_financial_statements_ws_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_financial_statements_ws_evidence",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "statement_type IN ('income_statement', 'balance_sheet', 'cash_flow_statement')",
            name="valid_statement_type",
        ),
        CheckConstraint(
            "reporting_period_type IN ('quarterly', 'half_yearly', 'annual', 'ttm')",
            name="valid_reporting_period_type",
        ),
        CheckConstraint("fiscal_year >= 1900 AND fiscal_year <= 2100", name="valid_fiscal_year"),
        CheckConstraint("period_start <= period_end", name="valid_period_bounds"),
        CheckConstraint(
            "reporting_period_type <> 'ttm' OR methodology_notes IS NOT NULL",
            name="ttm_requires_methodology",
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
    statement_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    reporting_period_type: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    fiscal_year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    publication_date: Mapped[date] = mapped_column(Date, nullable=False)
    filing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(
        String(10), ForeignKey("ref_currencies.code", ondelete="RESTRICT"), nullable=False
    )
    reporting_standard: Mapped[str | None] = mapped_column(String(40), nullable=True)
    methodology_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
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
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=func.now(),
    )
