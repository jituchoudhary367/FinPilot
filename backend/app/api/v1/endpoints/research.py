"""Workspace-scoped REST API endpoints for research workflows, agents, and executions."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.errors import AppException
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.mcp.cache import MCPCacheManager
from app.repositories.orchestration_repository import OrchestrationRepository
from app.schemas.common import PaginatedResponse
from app.schemas.orchestration import (
    AgentExecutionResponse,
    AgentRegistrationCreateRequest,
    AgentRegistrationResponse,
    CancelResearchRequest,
    LLMExecutionResponse,
    ResearchRunCreateRequest,
    ResearchRunDetailResponse,
    ResearchRunResponse,
    WorkflowEventResponse,
    WorkflowGraphResponse,
)
from app.schemas.reports import (
    ResearchRunRerunRequest,
    ResearchRunUpdateRequest,
    ResearchStatusSummaryResponse,
)
from app.services.research_orchestration_service import (
    build_research_status_summary,
    build_run_detail_response,
    cancel_research_run,
    create_research_run,
    enrich_run_responses,
    get_workflow_graph,
    register_agent_in_db,
    rerun_research_run,
    update_research_run,
)

research_router = APIRouter(tags=["Research & Agent Orchestration"])


@research_router.post(
    "/research",
    response_model=ResearchRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_research(
    request: Request,
    payload: ResearchRunCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_MANAGE)
    ),
) -> ResearchRunDetailResponse:
    """Create, plan, and execute (or enqueue) a workspace-scoped research workflow run."""
    return await create_research_run(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        payload=payload,
        registry=request.app.state.agent_registry,
        settings=request.app.state.settings,
        llm_provider=request.app.state.llm_provider,
        redis_client=request.app.state.redis_client,
        connection_manager=request.app.state.mcp_connection_manager,
        cache_manager=MCPCacheManager(request.app.state.redis_client),
        telemetry=request.app.state.mcp_telemetry,
        session_factory=request.app.state.db_session_factory,
        request_id=getattr(request.state, "request_id", None),
    )


@research_router.get(
    "/research",
    response_model=PaginatedResponse[ResearchRunResponse],
)
async def list_research(
    status_filter: str | None = Query(default=None, alias="status"),
    research_category: str | None = Query(default=None),
    qa_status: str | None = Query(default=None),
    entity_id: UUID | None = Query(default=None),
    created_by: UUID | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    search: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> PaginatedResponse[ResearchRunResponse]:
    """List workspace research workflow runs with full filter support."""
    rows, total = await OrchestrationRepository.list_runs(
        db,
        workspace_id=context.workspace.id,
        status_filter=status_filter,
        category_filter=research_category,
        qa_status=qa_status,
        entity_id=entity_id,
        created_by=created_by,
        date_from=date_from,
        date_to=date_to,
        search=search,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )
    items = await enrich_run_responses(db, workspace_id=context.workspace.id, runs=rows)
    return PaginatedResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@research_router.get(
    "/research/{run_id}",
    response_model=ResearchRunDetailResponse,
)
async def get_research_detail(
    run_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> ResearchRunDetailResponse:
    """Inspect a single research workflow run, plan, tasks, outputs, checkpoints, and events."""
    run = await OrchestrationRepository.get_run(
        db, workspace_id=context.workspace.id, run_id=run_id
    )
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")
    return await build_run_detail_response(db, workspace_id=context.workspace.id, run=run)


@research_router.patch(
    "/research/{run_id}",
    response_model=ResearchRunResponse,
)
async def patch_research(
    request: Request,
    run_id: UUID,
    payload: ResearchRunUpdateRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_MANAGE)
    ),
) -> ResearchRunResponse:
    """Rename or archive a workspace research run while preserving completed outputs."""
    return await update_research_run(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        run_id=run_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@research_router.get(
    "/research/{run_id}/status",
    response_model=ResearchStatusSummaryResponse,
)
async def get_research_status(
    run_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> ResearchStatusSummaryResponse:
    """Return lightweight workflow execution & QA status summary for bounded UI polling."""
    return await build_research_status_summary(db, workspace_id=context.workspace.id, run_id=run_id)


@research_router.post(
    "/research/{run_id}/rerun",
    response_model=ResearchRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def rerun_research(
    request: Request,
    run_id: UUID,
    payload: ResearchRunRerunRequest | None = None,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_MANAGE)
    ),
) -> ResearchRunDetailResponse:
    """Launch a child research iteration linked to the parent run cleanly."""
    return await rerun_research_run(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        parent_run_id=run_id,
        payload=payload or ResearchRunRerunRequest(),
        registry=request.app.state.agent_registry,
        settings=request.app.state.settings,
        llm_provider=request.app.state.llm_provider,
        redis_client=request.app.state.redis_client,
        connection_manager=request.app.state.mcp_connection_manager,
        cache_manager=MCPCacheManager(request.app.state.redis_client),
        telemetry=request.app.state.mcp_telemetry,
        session_factory=request.app.state.db_session_factory,
        request_id=getattr(request.state, "request_id", None),
    )


@research_router.post(
    "/research/{run_id}/cancel",
    response_model=ResearchRunDetailResponse,
)
async def cancel_research(
    request: Request,
    run_id: UUID,
    payload: CancelResearchRequest | None = None,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_CANCEL)
    ),
) -> ResearchRunDetailResponse:
    """Cancel an active research workflow run and pending/queued tasks cleanly."""
    reason = payload.reason if payload else "Cancelled by workspace user"
    return await cancel_research_run(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        run_id=run_id,
        reason=reason,
        registry=request.app.state.agent_registry,
        settings=request.app.state.settings,
        request_id=getattr(request.state, "request_id", None),
    )


@research_router.get(
    "/research/{run_id}/graph",
    response_model=WorkflowGraphResponse,
)
async def get_research_graph(
    run_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> WorkflowGraphResponse:
    """Inspect the planned workflow DAG nodes, dependencies, topological order, and batches."""
    return await get_workflow_graph(db, workspace_id=context.workspace.id, run_id=run_id)


@research_router.get(
    "/research/{run_id}/events",
    response_model=PaginatedResponse[WorkflowEventResponse],
)
async def list_research_events(
    run_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> PaginatedResponse[WorkflowEventResponse]:
    """List append-only orchestration state transitions and events for a research run."""
    run = await OrchestrationRepository.get_run(
        db, workspace_id=context.workspace.id, run_id=run_id
    )
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")
    rows, total = await OrchestrationRepository.list_events(
        db,
        workspace_id=context.workspace.id,
        run_id=run.id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[WorkflowEventResponse.model_validate(ev) for ev in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@research_router.get(
    "/agents",
    response_model=PaginatedResponse[AgentRegistrationResponse],
)
async def list_agents(
    active_only: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    _context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.AGENT_READ)
    ),
) -> PaginatedResponse[AgentRegistrationResponse]:
    """List registered FinPilot agents, versions, capabilities, and allowed MCP tools."""
    rows, total = await OrchestrationRepository.list_agent_registrations(
        db, active_only=active_only, limit=limit, offset=offset
    )
    return PaginatedResponse(
        items=[AgentRegistrationResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@research_router.post(
    "/agents",
    response_model=AgentRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_agent(
    payload: AgentRegistrationCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.AGENT_MANAGE)
    ),
) -> AgentRegistrationResponse:
    """Register an explicit versioned agent capability record."""
    return await register_agent_in_db(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        payload=payload,
    )


@research_router.get(
    "/executions",
    response_model=PaginatedResponse[AgentExecutionResponse],
)
async def list_executions(
    run_id: UUID | None = Query(default=None),
    agent_type: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> PaginatedResponse[AgentExecutionResponse]:
    """List per-attempt agent executions inside the active workspace."""
    rows, total = await OrchestrationRepository.list_agent_executions(
        db,
        workspace_id=context.workspace.id,
        run_id=run_id,
        agent_type=agent_type,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[AgentExecutionResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@research_router.get(
    "/executions/{execution_id}",
    response_model=AgentExecutionResponse,
)
async def get_execution_detail(
    execution_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> AgentExecutionResponse:
    """Inspect a single workspace-scoped AgentExecution attempt record."""
    row = await OrchestrationRepository.get_agent_execution(
        db,
        workspace_id=context.workspace.id,
        execution_id=execution_id,
    )
    if row is None:
        raise AppException(
            "Agent execution not found", status_code=404, code="agent_execution_not_found"
        )
    return AgentExecutionResponse.model_validate(row)


@research_router.get(
    "/executions/{execution_id}/llm",
    response_model=PaginatedResponse[LLMExecutionResponse],
)
async def list_execution_llm_records(
    execution_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> PaginatedResponse[LLMExecutionResponse]:
    """Inspect LLM telemetry records emitted during a specific agent execution."""
    row = await OrchestrationRepository.get_agent_execution(
        db,
        workspace_id=context.workspace.id,
        execution_id=execution_id,
    )
    if row is None:
        raise AppException(
            "Agent execution not found", status_code=404, code="agent_execution_not_found"
        )
    rows, total = await OrchestrationRepository.list_llm_records(
        db,
        workspace_id=context.workspace.id,
        agent_execution_id=row.id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[LLMExecutionResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
