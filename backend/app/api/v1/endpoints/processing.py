"""Workspace-scoped Phase 5 Financial Data Processing, Calculation, and Lineage endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.config import Settings
from app.core.errors import AppException
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.processing.calculations.calculator import execute_calculation
from app.repositories.processing_repository import ProcessingRepository
from app.schemas.common import PaginatedResponse
from app.schemas.processing import (
    CalculationRecordResponse,
    CalculationRequest,
    ProcessingRunCreateRequest,
    ProcessingRunDetailResponse,
    ProcessingRunResponse,
    ProcessingStageResponse,
    ProvenanceLineageResponse,
    RawDataRecordResponse,
    ReconciliationRecordResponse,
    ValidationResultResponse,
)
from app.services.data_processing_service import execute_processing_run
from app.services.lineage_service import build_entity_lineage

processing_router = APIRouter(tags=["Financial Data Processing Engine"])


def _req_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _redis(request: Request) -> Redis | None:
    return getattr(request.app.state, "redis_client", None)


def _conn_manager(request: Request) -> MCPConnectionManager:
    return request.app.state.mcp_connection_manager


def _telemetry(request: Request) -> MCPTelemetryRegistry:
    return request.app.state.mcp_telemetry


@processing_router.post(
    "/data-processing/runs",
    response_model=ProcessingRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute or idempotently replay a financial data processing run",
)
async def create_processing_run_endpoint(
    payload: ProcessingRunCreateRequest,
    request: Request,
    response: Response,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_EXECUTE)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> ProcessingRunDetailResponse:
    result = await execute_processing_run(
        db,
        workspace_id=ctx.workspace.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        settings=_settings(request),
        redis_client=_redis(request),
        connection_manager=_conn_manager(request),
        telemetry=_telemetry(request),
        request_id=_req_id(request),
    )
    if result.idempotent_replay:
        response.status_code = status.HTTP_200_OK
    return result


@processing_router.get(
    "/data-processing/runs",
    response_model=PaginatedResponse[ProcessingRunResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace financial data processing runs",
)
async def list_processing_runs_endpoint(
    domain: str | None = Query(default=None),
    run_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[ProcessingRunResponse]:
    items, total = await ProcessingRepository.list_runs(
        db,
        ctx.workspace.id,
        domain=domain,
        status=run_status,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[ProcessingRunResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@processing_router.get(
    "/data-processing/runs/{run_id}",
    response_model=ProcessingRunDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get financial data processing run details",
)
async def get_processing_run_endpoint(
    run_id: UUID,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> ProcessingRunDetailResponse:
    run = await ProcessingRepository.get_run_by_id(db, ctx.workspace.id, run_id)
    if run is None:
        raise AppException(
            "Data processing run was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="processing_run_not_found",
        )
    stages = await ProcessingRepository.list_stages_for_run(db, ctx.workspace.id, run.id)
    detail = ProcessingRunDetailResponse.model_validate(run)
    detail.stages = [ProcessingStageResponse.model_validate(s) for s in stages]
    return detail


@processing_router.get(
    "/data-processing/runs/{run_id}/stages",
    response_model=list[ProcessingStageResponse],
    status_code=status.HTTP_200_OK,
    summary="Inspect stage-by-stage execution outputs for a processing run",
)
async def list_processing_run_stages_endpoint(
    run_id: UUID,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> list[ProcessingStageResponse]:
    run = await ProcessingRepository.get_run_by_id(db, ctx.workspace.id, run_id)
    if run is None:
        raise AppException(
            "Data processing run was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="processing_run_not_found",
        )
    stages = await ProcessingRepository.list_stages_for_run(db, ctx.workspace.id, run.id)
    return [ProcessingStageResponse.model_validate(s) for s in stages]


@processing_router.get(
    "/raw-data",
    response_model=PaginatedResponse[RawDataRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="List immutable raw financial data records stored for a workspace",
)
async def list_raw_data_endpoint(
    provider_code: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    content_hash: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[RawDataRecordResponse]:
    items, total = await ProcessingRepository.list_raw_records(
        db,
        ctx.workspace.id,
        provider_code=provider_code.upper() if provider_code else None,
        domain=domain,
        content_hash=content_hash,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[RawDataRecordResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@processing_router.get(
    "/raw-data/{raw_record_id}",
    response_model=RawDataRecordResponse,
    status_code=status.HTTP_200_OK,
    summary="Get an immutable raw financial data record",
)
async def get_raw_data_endpoint(
    raw_record_id: UUID,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> RawDataRecordResponse:
    record = await ProcessingRepository.get_raw_record(db, ctx.workspace.id, raw_record_id)
    if record is None:
        raise AppException(
            "Raw data record was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="raw_record_not_found",
        )
    return RawDataRecordResponse.model_validate(record)


@processing_router.get(
    "/validation/results",
    response_model=PaginatedResponse[ValidationResultResponse],
    status_code=status.HTTP_200_OK,
    summary="List layered validation results for workspace processing runs",
)
async def list_validation_results_endpoint(
    run_id: UUID | None = Query(default=None),
    validation_status: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[ValidationResultResponse]:
    items, total = await ProcessingRepository.list_validation_results(
        db,
        ctx.workspace.id,
        run_id=run_id,
        validation_status=validation_status,
        entity_type=entity_type,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[ValidationResultResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@processing_router.get(
    "/validation/results/{validation_id}",
    response_model=ValidationResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a workspace validation result record",
)
async def get_validation_result_endpoint(
    validation_id: UUID,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> ValidationResultResponse:
    row = await ProcessingRepository.get_validation_result(db, ctx.workspace.id, validation_id)
    if row is None:
        raise AppException(
            "Validation result was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="validation_result_not_found",
        )
    return ValidationResultResponse.model_validate(row)


@processing_router.get(
    "/reconciliation/conflicts",
    response_model=PaginatedResponse[ReconciliationRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="List detected financial reconciliation conflicts and restatements",
)
async def list_reconciliation_conflicts_endpoint(
    conflict_status: str | None = Query(default=None),
    metric_code: str | None = Query(default=None),
    conflicts_only: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[ReconciliationRecordResponse]:
    items, total = await ProcessingRepository.list_reconciliations(
        db,
        ctx.workspace.id,
        conflict_status=conflict_status,
        metric_code=metric_code.upper() if metric_code else None,
        conflicts_only=conflicts_only,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[ReconciliationRecordResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@processing_router.get(
    "/reconciliation/{reconciliation_id}",
    response_model=ReconciliationRecordResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a specific financial reconciliation decision record",
)
async def get_reconciliation_endpoint(
    reconciliation_id: UUID,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> ReconciliationRecordResponse:
    row = await ProcessingRepository.get_reconciliation(db, ctx.workspace.id, reconciliation_id)
    if row is None:
        raise AppException(
            "Reconciliation record was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="reconciliation_not_found",
        )
    return ReconciliationRecordResponse.model_validate(row)


@processing_router.post(
    "/calculations",
    response_model=CalculationRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute a deterministic Decimal financial calculation from verified observations",
)
async def create_calculation_endpoint(
    payload: CalculationRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_EXECUTE)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> CalculationRecordResponse:
    record = await execute_calculation(
        db,
        workspace_id=ctx.workspace.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        request_id=_req_id(request),
    )
    return CalculationRecordResponse.model_validate(record)


@processing_router.get(
    "/calculations",
    response_model=PaginatedResponse[CalculationRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="List deterministic workspace financial calculation records",
)
async def list_calculations_endpoint(
    company_id: UUID | None = Query(default=None),
    metric_name: str | None = Query(default=None),
    calc_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[CalculationRecordResponse]:
    items, total = await ProcessingRepository.list_calculations(
        db,
        ctx.workspace.id,
        company_id=company_id,
        metric_name=metric_name,
        calc_status=calc_status,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[CalculationRecordResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@processing_router.get(
    "/calculations/{calculation_id}",
    response_model=CalculationRecordResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a deterministic calculation record and input lineage",
)
async def get_calculation_endpoint(
    calculation_id: UUID,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> CalculationRecordResponse:
    row = await ProcessingRepository.get_calculation(db, ctx.workspace.id, calculation_id)
    if row is None:
        raise AppException(
            "Calculation record was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="calculation_not_found",
        )
    return CalculationRecordResponse.model_validate(row)


@processing_router.get(
    "/provenance/{entity_type}/{entity_id}",
    response_model=ProvenanceLineageResponse,
    status_code=status.HTTP_200_OK,
    summary="Reconstruct full end-to-end financial data provenance and transformation lineage",
)
async def get_entity_provenance_endpoint(
    entity_type: str,
    entity_id: UUID,
    ctx: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.PROCESSING_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> ProvenanceLineageResponse:
    return await build_entity_lineage(
        db,
        workspace_id=ctx.workspace.id,
        entity_type=entity_type,
        entity_id=entity_id,
    )
