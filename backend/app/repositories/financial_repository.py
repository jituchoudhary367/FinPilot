"""Workspace-scoped financial statement and financial metric repositories."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reference_data import ReportingPeriodType, StatementType
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement
from app.repositories.base import apply_exact_filters, paginate_scalars


class FinancialRepository:
    """Persistence operations for financial statements and financial metrics."""

    async def get_statement_in_workspace(
        self, db: AsyncSession, *, workspace_id: UUID, statement_id: UUID
    ) -> FinancialStatement | None:
        return await db.scalar(
            select(FinancialStatement).where(
                FinancialStatement.workspace_id == workspace_id,
                FinancialStatement.id == statement_id,
            )
        )

    async def list_statements_in_workspace(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        company_id: UUID | None = None,
        statement_type: StatementType | None = None,
        reporting_period_type: ReportingPeriodType | None = None,
        fiscal_year: int | None = None,
        source_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[FinancialStatement], int]:
        stmt = (
            select(FinancialStatement)
            .where(FinancialStatement.workspace_id == workspace_id)
            .order_by(FinancialStatement.period_end.desc(), FinancialStatement.created_at.desc())
        )
        stmt = apply_exact_filters(
            stmt,
            [
                FinancialStatement.company_id == company_id if company_id else None,
                (
                    FinancialStatement.statement_type == statement_type.value
                    if statement_type
                    else None
                ),
                (
                    FinancialStatement.reporting_period_type == reporting_period_type.value
                    if reporting_period_type
                    else None
                ),
                FinancialStatement.fiscal_year == fiscal_year if fiscal_year is not None else None,
                FinancialStatement.source_id == source_id if source_id else None,
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create_statement(
        self, db: AsyncSession, statement: FinancialStatement
    ) -> FinancialStatement:
        db.add(statement)
        await db.flush()
        return statement

    async def list_metrics_in_workspace(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        company_id: UUID | None = None,
        statement_id: UUID | None = None,
        metric_code: str | None = None,
        reporting_period_type: ReportingPeriodType | None = None,
        source_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[FinancialMetric], int]:
        stmt = (
            select(FinancialMetric)
            .where(FinancialMetric.workspace_id == workspace_id)
            .order_by(FinancialMetric.period_end.desc(), FinancialMetric.metric_code.asc())
        )
        stmt = apply_exact_filters(
            stmt,
            [
                FinancialMetric.company_id == company_id if company_id else None,
                FinancialMetric.statement_id == statement_id if statement_id else None,
                (
                    FinancialMetric.metric_code == metric_code.strip().upper()
                    if metric_code
                    else None
                ),
                (
                    FinancialMetric.reporting_period_type == reporting_period_type.value
                    if reporting_period_type
                    else None
                ),
                FinancialMetric.source_id == source_id if source_id else None,
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create_metric(self, db: AsyncSession, metric: FinancialMetric) -> FinancialMetric:
        db.add(metric)
        await db.flush()
        return metric
