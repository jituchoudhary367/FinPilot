"""Workspace-scoped financial statement and financial metric endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.permissions import Permission
from app.core.reference_data import MetricType, MetricUnit, ReportingPeriodType, StatementType
from app.db.session import get_db_session
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement
from app.schemas.common import PaginatedResponse
from app.schemas.financial_metric import FinancialMetricCreateRequest, FinancialMetricResponse
from app.schemas.financial_statement import (
    FinancialStatementCreateRequest,
    FinancialStatementResponse,
)
from app.services.financial_data_service import (
    create_financial_metric,
    create_financial_statement,
    get_financial_statement,
    list_financial_metrics,
    list_financial_statements,
)

financial_router = APIRouter(tags=["Financial Data"])


def _to_statement_response(stmt: FinancialStatement) -> FinancialStatementResponse:
    return FinancialStatementResponse(
        id=stmt.id,
        workspace_id=stmt.workspace_id,
        company_id=stmt.company_id,
        statement_type=StatementType(stmt.statement_type),
        reporting_period_type=ReportingPeriodType(stmt.reporting_period_type),
        fiscal_year=stmt.fiscal_year,
        period_start=stmt.period_start,
        period_end=stmt.period_end,
        publication_date=stmt.publication_date,
        filing_date=stmt.filing_date,
        currency=stmt.currency,
        reporting_standard=stmt.reporting_standard,
        methodology_notes=stmt.methodology_notes,
        source_id=stmt.source_id,
        evidence_id=stmt.evidence_id,
        created_at=stmt.created_at,
        updated_at=stmt.updated_at,
    )


def _to_metric_response(metric: FinancialMetric) -> FinancialMetricResponse:
    return FinancialMetricResponse(
        id=metric.id,
        workspace_id=metric.workspace_id,
        company_id=metric.company_id,
        statement_id=metric.statement_id,
        metric_code=metric.metric_code,
        metric_name=metric.metric_name,
        metric_type=MetricType(metric.metric_type),
        value=metric.value,
        original_value=metric.original_value,
        unit=MetricUnit(metric.unit),
        currency=metric.currency,
        period_start=metric.period_start,
        period_end=metric.period_end,
        reporting_period_type=ReportingPeriodType(metric.reporting_period_type),
        source_id=metric.source_id,
        evidence_id=metric.evidence_id,
        created_at=metric.created_at,
    )


@financial_router.post(
    "/financial-statements",
    response_model=FinancialStatementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a normalized financial statement",
)
async def create_financial_statement_endpoint(
    payload: FinancialStatementCreateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> FinancialStatementResponse:
    statement = await create_financial_statement(db, workspace_id=ctx.workspace.id, payload=payload)
    return _to_statement_response(statement)


@financial_router.get(
    "/financial-statements",
    response_model=PaginatedResponse[FinancialStatementResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace financial statements",
)
async def list_financial_statements_endpoint(
    company_id: UUID | None = Query(default=None),
    statement_type: StatementType | None = Query(default=None),
    reporting_period_type: ReportingPeriodType | None = Query(default=None),
    fiscal_year: int | None = Query(default=None, ge=1900, le=2100),
    source_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[FinancialStatementResponse]:
    items, total = await list_financial_statements(
        db,
        workspace_id=ctx.workspace.id,
        company_id=company_id,
        statement_type=statement_type,
        reporting_period_type=reporting_period_type,
        fiscal_year=fiscal_year,
        source_id=source_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_statement_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@financial_router.get(
    "/financial-statements/{statement_id}",
    response_model=FinancialStatementResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace financial statement details",
)
async def get_financial_statement_endpoint(
    statement_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> FinancialStatementResponse:
    statement = await get_financial_statement(
        db, workspace_id=ctx.workspace.id, statement_id=statement_id
    )
    return _to_statement_response(statement)


@financial_router.post(
    "/financial-metrics",
    response_model=FinancialMetricResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a financial metric observation",
)
async def create_financial_metric_endpoint(
    payload: FinancialMetricCreateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> FinancialMetricResponse:
    metric = await create_financial_metric(db, workspace_id=ctx.workspace.id, payload=payload)
    return _to_metric_response(metric)


@financial_router.get(
    "/financial-metrics",
    response_model=PaginatedResponse[FinancialMetricResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace financial metrics",
)
async def list_financial_metrics_endpoint(
    company_id: UUID | None = Query(default=None),
    statement_id: UUID | None = Query(default=None),
    metric_code: str | None = Query(default=None),
    reporting_period_type: ReportingPeriodType | None = Query(default=None),
    source_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[FinancialMetricResponse]:
    items, total = await list_financial_metrics(
        db,
        workspace_id=ctx.workspace.id,
        company_id=company_id,
        statement_id=statement_id,
        metric_code=metric_code,
        reporting_period_type=reporting_period_type,
        source_id=source_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_metric_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
