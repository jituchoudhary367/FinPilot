"""Workspace-scoped financial statement and financial metric domain services."""

from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.core.reference_data import ReportingPeriodType, StatementType
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement
from app.repositories.financial_repository import FinancialRepository
from app.schemas.financial_metric import FinancialMetricCreateRequest
from app.schemas.financial_statement import FinancialStatementCreateRequest
from app.services.company_service import get_company
from app.services.validation_helpers import (
    handle_db_conflicts,
    require_source,
    require_workspace_evidence,
    validate_reference_codes,
)

_repo = FinancialRepository()


async def create_financial_statement(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    payload: FinancialStatementCreateRequest,
) -> FinancialStatement:
    """Create a normalized financial statement inside the active workspace."""
    await get_company(db, workspace_id=workspace_id, company_id=payload.company_id)
    await validate_reference_codes(db, currency=payload.currency)
    await require_source(db, payload.source_id)
    await require_workspace_evidence(db, workspace_id=workspace_id, evidence_id=payload.evidence_id)

    statement = FinancialStatement(
        workspace_id=workspace_id,
        company_id=payload.company_id,
        statement_type=payload.statement_type.value,
        reporting_period_type=payload.reporting_period_type.value,
        fiscal_year=payload.fiscal_year,
        period_start=payload.period_start,
        period_end=payload.period_end,
        publication_date=payload.publication_date,
        filing_date=payload.filing_date,
        currency=payload.currency,
        reporting_standard=payload.reporting_standard,
        methodology_notes=payload.methodology_notes,
        source_id=payload.source_id,
        evidence_id=payload.evidence_id,
    )
    async with handle_db_conflicts(
        db,
        conflict_message=(
            "Financial statement for this company, period, type, and source already exists"
        ),
        conflict_code="financial_statement_duplicate_conflict",
    ):
        await _repo.create_statement(db, statement)
    return statement


async def get_financial_statement(
    db: AsyncSession, *, workspace_id: UUID, statement_id: UUID
) -> FinancialStatement:
    """Retrieve a workspace-scoped financial statement or raise 404."""
    statement = await _repo.get_statement_in_workspace(
        db, workspace_id=workspace_id, statement_id=statement_id
    )
    if statement is None:
        raise AppException(
            "Financial statement not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="financial_statement_not_found",
        )
    return statement


async def list_financial_statements(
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
    """List workspace-scoped financial statements with filters and pagination."""
    return await _repo.list_statements_in_workspace(
        db,
        workspace_id=workspace_id,
        company_id=company_id,
        statement_type=statement_type,
        reporting_period_type=reporting_period_type,
        fiscal_year=fiscal_year,
        source_id=source_id,
        limit=limit,
        offset=offset,
    )


async def create_financial_metric(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    payload: FinancialMetricCreateRequest,
) -> FinancialMetric:
    """Create a normalized financial metric observation inside the active workspace."""
    await get_company(db, workspace_id=workspace_id, company_id=payload.company_id)
    if payload.statement_id is not None:
        stmt = await get_financial_statement(
            db, workspace_id=workspace_id, statement_id=payload.statement_id
        )
        if stmt.company_id != payload.company_id:
            raise AppException(
                "Referenced financial statement belongs to a different company",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="statement_company_mismatch",
            )
    if payload.currency is not None:
        await validate_reference_codes(db, currency=payload.currency)
    await require_source(db, payload.source_id)
    await require_workspace_evidence(db, workspace_id=workspace_id, evidence_id=payload.evidence_id)

    metric = FinancialMetric(
        workspace_id=workspace_id,
        company_id=payload.company_id,
        statement_id=payload.statement_id,
        metric_code=payload.metric_code,
        metric_name=payload.metric_name,
        metric_type=payload.metric_type.value,
        value=payload.value,
        original_value=payload.original_value,
        unit=payload.unit.value,
        currency=payload.currency,
        period_start=payload.period_start,
        period_end=payload.period_end,
        reporting_period_type=payload.reporting_period_type.value,
        source_id=payload.source_id,
        evidence_id=payload.evidence_id,
    )
    async with handle_db_conflicts(
        db,
        conflict_message=(
            "Financial metric observation for this company, code, period, and source already exists"
        ),
        conflict_code="financial_metric_duplicate_conflict",
    ):
        await _repo.create_metric(db, metric)
    return metric


async def list_financial_metrics(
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
    """List workspace-scoped financial metrics with filters and pagination."""
    return await _repo.list_metrics_in_workspace(
        db,
        workspace_id=workspace_id,
        company_id=company_id,
        statement_id=statement_id,
        metric_code=metric_code,
        reporting_period_type=reporting_period_type,
        source_id=source_id,
        limit=limit,
        offset=offset,
    )
