"""Orchestration service for idempotent Phase 5 financial data processing runs."""

import hashlib
import json
from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from redis.asyncio import Redis
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppException
from app.core.processing_types import ProcessingStatus
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.models.data_processing_run import DataProcessingRun, DataProcessingStage
from app.processing.pipeline.context import PipelineContext
from app.processing.pipeline.runner import ProcessingPipelineRunner
from app.processing.pipeline.stages import (
    AcquisitionAndPreservationStage,
    ExtractionStage,
    NormalizationStage,
    ReconciliationAndPersistenceStage,
    ValidationStage,
)
from app.repositories.mcp_repository import MCPServerRepository
from app.repositories.processing_repository import ProcessingRepository
from app.schemas.processing import (
    ProcessingRunCreateRequest,
    ProcessingRunDetailResponse,
    ProcessingStageResponse,
)
from app.services.audit import add_audit_event
from app.services.validation_helpers import require_source


def compute_default_idempotency_key(payload: ProcessingRunCreateRequest) -> str:
    """Derive a stable SHA-256 idempotency key from processing inputs."""
    body = {
        "domain": payload.domain.value,
        "server_id": str(payload.server_id) if payload.server_id else None,
        "tool_id": str(payload.tool_id) if payload.tool_id else None,
        "tool_name": payload.tool_name,
        "agent_identity": payload.agent_identity,
        "arguments": payload.arguments,
        "raw_record_id": str(payload.raw_record_id) if payload.raw_record_id else None,
        "supersedes_raw_record_id": (
            str(payload.supersedes_raw_record_id) if payload.supersedes_raw_record_id else None
        ),
        "company_id": str(payload.company_id) if payload.company_id else None,
        "security_id": str(payload.security_id) if payload.security_id else None,
        "target_currency": payload.target_currency,
        "exchange_rate": (
            payload.exchange_rate.model_dump(mode="json") if payload.exchange_rate else None
        ),
        "processing_version": payload.processing_version,
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def execute_processing_run(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    payload: ProcessingRunCreateRequest,
    settings: Settings,
    redis_client: Redis | None,
    connection_manager: MCPConnectionManager,
    telemetry: MCPTelemetryRegistry,
    request_id: str | None = None,
) -> ProcessingRunDetailResponse:
    """Create or idempotently replay a multi-stage financial data processing pipeline run."""
    idem_key = payload.idempotency_key or compute_default_idempotency_key(payload)
    existing_run = await ProcessingRepository.get_run_by_idempotency(db, workspace_id, idem_key)

    if existing_run is not None and existing_run.status in (
        ProcessingStatus.VALIDATED.value,
        ProcessingStatus.REQUIRES_REVIEW.value,
    ):
        stages = await ProcessingRepository.list_stages_for_run(db, workspace_id, existing_run.id)
        resp = ProcessingRunDetailResponse.model_validate(existing_run)
        resp.stages = [ProcessingStageResponse.model_validate(s) for s in stages]
        resp.idempotent_replay = True
        return resp

    # Resolve authoritative source_id
    resolved_source_id = payload.source_id
    if resolved_source_id is None and payload.raw_record_id is not None:
        raw_existing = await ProcessingRepository.get_raw_record(
            db, workspace_id, payload.raw_record_id
        )
        if raw_existing is None:
            raise AppException(
                "Referenced raw_record_id was not found in this workspace",
                status_code=status.HTTP_404_NOT_FOUND,
                code="raw_record_not_found",
            )
        resolved_source_id = raw_existing.source_id
    elif resolved_source_id is None and payload.server_id is not None:
        server = await MCPServerRepository.get_by_id(db, workspace_id, payload.server_id)
        if server is None:
            raise AppException(
                "MCP server was not found in this workspace",
                status_code=status.HTTP_404_NOT_FOUND,
                code="mcp_server_not_found",
            )
        resolved_source_id = server.source_id

    if resolved_source_id is None:
        raise AppException(
            "source_id is required (either explicitly or configured on the registered MCP server)",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="missing_source_attribution",
        )
    await require_source(db, resolved_source_id, require_active=True)

    now = datetime.now(tz=UTC)
    if existing_run is not None:
        # Retry an earlier failed run safely without allocating duplicate run IDs
        run = existing_run
        await db.execute(
            delete(DataProcessingStage).where(
                DataProcessingStage.workspace_id == workspace_id,
                DataProcessingStage.run_id == run.id,
            )
        )
        run.status = ProcessingStatus.RECEIVED.value
        run.error_message = None
        run.completed_at = None
        run.started_at = now
        run.updated_at = now
    else:
        run = DataProcessingRun(
            workspace_id=workspace_id,
            idempotency_key=idem_key,
            processing_version=payload.processing_version,
            domain=payload.domain.value,
            status=ProcessingStatus.RECEIVED.value,
            source_id=resolved_source_id,
            agent_identity=payload.agent_identity,
            request_parameters=payload.model_dump(mode="json", exclude={"arguments"}),
            started_at=now,
            created_by=actor_user_id,
            created_at=now,
            updated_at=now,
        )
        db.add(run)
    await db.flush()

    context = PipelineContext(
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        run=run,
        domain=payload.domain,
        source_id=resolved_source_id,
        company_id=payload.company_id,
        security_id=payload.security_id,
        target_currency=payload.target_currency,
        exchange_rate=payload.exchange_rate,
    )

    runner = ProcessingPipelineRunner(
        db,
        stages=[
            AcquisitionAndPreservationStage(
                db,
                payload=payload,
                settings=settings,
                redis_client=redis_client,
                connection_manager=connection_manager,
                telemetry=telemetry,
                request_id=request_id,
            ),
            ExtractionStage(),
            NormalizationStage(),
            ValidationStage(db),
            ReconciliationAndPersistenceStage(db),
        ],
    )

    try:
        stages = await runner.run(context)
    except AppException as exc:
        add_audit_event(
            db,
            action="processing.run.failed",
            outcome="failure",
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            resource_type="data_processing_run",
            resource_id=str(run.id),
            request_id=request_id,
            metadata={"code": exc.code, "message": exc.message},
        )
        await db.commit()
        raise
    except Exception as exc:
        add_audit_event(
            db,
            action="processing.run.failed",
            outcome="failure",
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            resource_type="data_processing_run",
            resource_id=str(run.id),
            request_id=request_id,
            metadata={"error": str(exc)[:300]},
        )
        await db.commit()
        raise AppException(
            f"Financial data processing pipeline failed: {exc}",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="processing_pipeline_failed",
        ) from exc

    add_audit_event(
        db,
        action="processing.run.completed",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="data_processing_run",
        resource_id=str(run.id),
        request_id=request_id,
        metadata={
            "domain": run.domain,
            "status": run.status,
            "raw_record_id": str(run.raw_record_id) if run.raw_record_id else None,
        },
    )
    await db.commit()

    detail = ProcessingRunDetailResponse.model_validate(run)
    detail.stages = [ProcessingStageResponse.model_validate(s) for s in stages]
    detail.idempotent_replay = False
    return detail
