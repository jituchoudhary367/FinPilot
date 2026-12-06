"""Workspace-scoped API endpoints for Guardrails, Evaluations, Research QA, and Feedback."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.errors import AppException
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.evaluations.datasets.dataset_registry import EvaluationDatasetRegistry
from app.repositories.orchestration_repository import OrchestrationRepository
from app.repositories.quality_repository import QualityRepository
from app.schemas.common import PaginatedResponse
from app.schemas.quality import (
    ClaimVerificationResponse,
    EvaluationCaseResultResponse,
    EvaluationDatasetResponse,
    EvaluationRunCreateRequest,
    EvaluationRunDetailResponse,
    EvaluationRunResponse,
    GuardrailPolicyResponse,
    GuardrailViolationResponse,
    QualityFeedbackCreateRequest,
    QualityFeedbackResponse,
    QualityMetricsResponse,
    RegressionCompareRequest,
    RegressionComparisonResponse,
    ResearchQAReportResponse,
    ResearchQARunRequest,
    ResearchVerificationSummaryResponse,
)
from app.services.quality_service import (
    build_qa_report_response,
    build_verification_summary,
    compare_and_persist_regression,
    create_quality_feedback,
    execute_and_persist_evaluation,
    get_workspace_quality_metrics,
    run_and_persist_research_qa,
)

quality_router = APIRouter(tags=["Guardrails, Evaluations & Research QA"])


@quality_router.post(
    "/evaluations/runs",
    response_model=EvaluationRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_evaluation_run(
    request: Request,
    payload: EvaluationRunCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.EVALUATION_RUN)
    ),
) -> EvaluationRunDetailResponse:
    """Execute a curated benchmark suite and persist evaluation run + case results."""
    run_row, case_rows = await execute_and_persist_evaluation(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    resp = EvaluationRunDetailResponse.model_validate(run_row)
    resp.case_results = [EvaluationCaseResultResponse.model_validate(c) for c in case_rows]
    return resp


@quality_router.get(
    "/evaluations/runs",
    response_model=PaginatedResponse[EvaluationRunResponse],
)
async def list_evaluation_runs(
    agent_type: str | None = Query(default=None),
    dataset_key: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> PaginatedResponse[EvaluationRunResponse]:
    """List workspace-scoped historical evaluation runs."""
    rows, total = await QualityRepository.list_eval_runs(
        db,
        workspace_id=context.workspace.id,
        agent_type=agent_type,
        dataset_key=dataset_key,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[EvaluationRunResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@quality_router.get(
    "/evaluations/runs/{run_id}",
    response_model=EvaluationRunDetailResponse,
)
async def get_evaluation_run(
    run_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> EvaluationRunDetailResponse:
    """Inspect an evaluation run and all case-level dimension outcomes."""
    run_row = await QualityRepository.get_eval_run(
        db, workspace_id=context.workspace.id, run_id=run_id
    )
    if run_row is None:
        raise AppException(
            "Evaluation run not found", status_code=404, code="evaluation_run_not_found"
        )
    cases = await QualityRepository.list_eval_case_results(
        db, workspace_id=context.workspace.id, run_id=run_row.id
    )
    resp = EvaluationRunDetailResponse.model_validate(run_row)
    resp.case_results = [EvaluationCaseResultResponse.model_validate(c) for c in cases]
    return resp


@quality_router.get(
    "/evaluations/datasets",
    response_model=PaginatedResponse[EvaluationDatasetResponse],
)
async def list_evaluation_datasets(
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> PaginatedResponse[EvaluationDatasetResponse]:
    """List curated, versioned benchmark datasets and SHA-256 checksums."""
    del context
    reg = EvaluationDatasetRegistry()
    entries = reg.list_datasets()
    items = [
        EvaluationDatasetResponse(
            dataset_key=e.dataset_key,
            name=e.name,
            dataset_version=e.dataset_version,
            agent_type=e.agent_type,
            research_category=e.research_category,
            description=e.description,
            case_count=len(e.cases),
            checksum=e.checksum,
        )
        for e in entries
    ]
    return PaginatedResponse(items=items, total=len(items), limit=100, offset=0)


@quality_router.get(
    "/evaluations/agents/{agent_id}",
    response_model=PaginatedResponse[EvaluationRunResponse],
)
async def list_agent_evaluations(
    agent_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> PaginatedResponse[EvaluationRunResponse]:
    """List historical evaluation runs targeting a specific specialized agent type."""
    rows, total = await QualityRepository.list_eval_runs(
        db,
        workspace_id=context.workspace.id,
        agent_type=agent_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[EvaluationRunResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@quality_router.get(
    "/evaluations/regressions",
    response_model=PaginatedResponse[RegressionComparisonResponse],
)
async def list_regression_comparisons(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> PaginatedResponse[RegressionComparisonResponse]:
    """List cross-version regression comparison reports for the active workspace."""
    rows, total = await QualityRepository.list_regressions(
        db, workspace_id=context.workspace.id, limit=limit, offset=offset
    )
    return PaginatedResponse(
        items=[RegressionComparisonResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@quality_router.post(
    "/evaluations/regressions/compare",
    response_model=RegressionComparisonResponse,
    status_code=status.HTTP_201_CREATED,
)
async def compare_regressions(
    request: Request,
    payload: RegressionCompareRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.EVALUATION_RUN)
    ),
) -> RegressionComparisonResponse:
    """Compare a candidate evaluation run against a baseline run cleanly."""
    row = await compare_and_persist_regression(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        baseline_run_id=payload.baseline_run_id,
        candidate_run_id=payload.candidate_run_id,
        request_id=getattr(request.state, "request_id", None),
    )
    return RegressionComparisonResponse.model_validate(row)


@quality_router.get(
    "/research/{research_id}/qa",
    response_model=ResearchQAReportResponse,
)
async def get_research_qa(
    research_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> ResearchQAReportResponse:
    """Retrieve the latest Research QA report for a workspace research run."""
    qa_row = await QualityRepository.get_latest_qa_report(
        db, workspace_id=context.workspace.id, research_id=research_id
    )
    if qa_row is None:
        raise AppException(
            "QA report not found for research run", status_code=404, code="qa_not_found"
        )
    return await build_qa_report_response(db, workspace_id=context.workspace.id, qa_row=qa_row)


@quality_router.post(
    "/research/{research_id}/qa/run",
    response_model=ResearchQAReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def trigger_research_qa(
    research_id: UUID,
    payload: ResearchQARunRequest | None = None,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_MANAGE)
    ),
) -> ResearchQAReportResponse:
    """Re-run claim verification, policy checks, and QA gates preserving history."""
    run = await OrchestrationRepository.get_run(
        db, workspace_id=context.workspace.id, run_id=research_id
    )
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")

    qa_row, _eval = await run_and_persist_research_qa(
        db,
        workspace_id=context.workspace.id,
        run=run,
        rerun_reason=payload.rerun_reason if payload else "Manual QA re-evaluation",
        actor_user_id=context.user.id,
        enforce_rerun_cap=True,
    )
    await db.commit()
    return await build_qa_report_response(db, workspace_id=context.workspace.id, qa_row=qa_row)


@quality_router.get(
    "/research/{research_id}/claims",
    response_model=PaginatedResponse[ClaimVerificationResponse],
)
async def list_research_claims(
    research_id: UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> PaginatedResponse[ClaimVerificationResponse]:
    """List verified, contradicted, unsupported, & unverifiable claims for a research run."""
    run = await OrchestrationRepository.get_run(
        db, workspace_id=context.workspace.id, run_id=research_id
    )
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")

    qa_row = await QualityRepository.get_latest_qa_report(
        db, workspace_id=context.workspace.id, research_id=research_id
    )
    rows, total = await QualityRepository.list_claims(
        db,
        workspace_id=context.workspace.id,
        research_id=research_id,
        qa_report_id=qa_row.id if qa_row else None,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[ClaimVerificationResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@quality_router.get(
    "/research/{research_id}/verification",
    response_model=ResearchVerificationSummaryResponse,
)
async def get_research_verification(
    research_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> ResearchVerificationSummaryResponse:
    """Inspect combined factual/numerical verification summary and QA outcome."""
    return await build_verification_summary(
        db, workspace_id=context.workspace.id, research_id=research_id
    )


@quality_router.get(
    "/guardrails/policies",
    response_model=PaginatedResponse[GuardrailPolicyResponse],
)
async def list_guardrail_policies(
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> PaginatedResponse[GuardrailPolicyResponse]:
    """List versioned FinPilot safety policies registered in PostgreSQL."""
    del context
    rows = await QualityRepository.list_policies(db, active_only=True)
    return PaginatedResponse(
        items=[GuardrailPolicyResponse.model_validate(r) for r in rows],
        total=len(rows),
        limit=100,
        offset=0,
    )


@quality_router.get(
    "/guardrails/violations",
    response_model=PaginatedResponse[GuardrailViolationResponse],
)
async def list_guardrail_violations(
    stage: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    research_id: UUID | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> PaginatedResponse[GuardrailViolationResponse]:
    """List workspace-scoped guardrail violations and warnings."""
    rows, total = await QualityRepository.list_violations(
        db,
        workspace_id=context.workspace.id,
        stage=stage,
        severity=severity,
        research_id=research_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[GuardrailViolationResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@quality_router.get(
    "/quality/metrics",
    response_model=QualityMetricsResponse,
)
async def get_quality_metrics(
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> QualityMetricsResponse:
    """Aggregate QA pass rates, claim verification stats, guardrails, and evaluation metrics."""
    return await get_workspace_quality_metrics(db, workspace_id=context.workspace.id)


@quality_router.post(
    "/quality/feedback",
    response_model=QualityFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_quality_feedback(
    request: Request,
    payload: QualityFeedbackCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_MANAGE)
    ),
) -> QualityFeedbackResponse:
    """Store an auditable quality feedback record without altering prompts or ground truth."""
    row = await create_quality_feedback(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return QualityFeedbackResponse.model_validate(row)


@quality_router.get(
    "/quality/feedback",
    response_model=PaginatedResponse[QualityFeedbackResponse],
)
async def list_quality_feedback(
    research_id: UUID | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_READ)
    ),
) -> PaginatedResponse[QualityFeedbackResponse]:
    """List workspace-scoped auditable quality feedback entries."""
    rows, total = await QualityRepository.list_feedback(
        db,
        workspace_id=context.workspace.id,
        research_id=research_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[QualityFeedbackResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@quality_router.post(
    "/feedback",
    response_model=QualityFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_feedback_alias(
    request: Request,
    payload: QualityFeedbackCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.QUALITY_MANAGE)
    ),
) -> QualityFeedbackResponse:
    """Record auditable user feedback via /feedback alias."""
    row = await create_quality_feedback(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return QualityFeedbackResponse.model_validate(row)


@quality_router.get(
    "/research/{research_id}/feedback",
    response_model=PaginatedResponse[QualityFeedbackResponse],
)
async def list_research_feedback(
    research_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> PaginatedResponse[QualityFeedbackResponse]:
    """List auditable feedback attached to a workspace research run."""
    rows, total = await QualityRepository.list_feedback(
        db,
        workspace_id=context.workspace.id,
        research_id=research_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[QualityFeedbackResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
