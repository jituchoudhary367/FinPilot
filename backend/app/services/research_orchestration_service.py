"""Workspace-scoped application service coordinating research planning, execution, & traces."""

from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_DNS, UUID, uuid4, uuid5

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.registry import AgentRegistry
from app.core.config import Settings
from app.core.errors import AppException
from app.core.orchestration_types import (
    TERMINAL_WORKFLOW_STATUSES,
    AgentExecutionStatus,
    OrchestrationFailureCategory,
    ResearchWorkflowStatus,
)
from app.db.session import set_db_tenant_context
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.engine import GuardrailsEngine
from app.llm.base import LLMProvider
from app.mcp.cache import MCPCacheManager
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.models.calculation_record import CalculationRecord
from app.models.company import Company
from app.models.evidence import EvidenceRecord
from app.models.orchestration import (
    AgentRegistration,
    ResearchRun,
    WorkflowDependency,
    WorkflowExecution,
    WorkflowPlan,
    WorkflowTask,
)
from app.models.portfolio import Portfolio
from app.models.quality import ResearchQAReport
from app.models.reports import ResearchReport
from app.observability.context import bind_observability_context, trace_id_var
from app.observability.cost import enforce_workspace_token_budget
from app.observability.metrics import RESEARCH_WORKFLOWS_TOTAL
from app.orchestration.dag import DAGValidationError, WorkflowDAG
from app.orchestration.execution_manager import ExecutionManager
from app.orchestration.planner import WorkflowPlanner
from app.repositories.orchestration_repository import OrchestrationRepository
from app.schemas.orchestration import (
    AgentExecutionResponse,
    AgentOutputResponse,
    AgentRegistrationCreateRequest,
    AgentRegistrationResponse,
    ExecutionBudget,
    ExecutionCheckpointResponse,
    PlannedDependencyEdge,
    PlannedTaskNode,
    ResearchContext,
    ResearchRunCreateRequest,
    ResearchRunDetailResponse,
    ResearchRunResponse,
    WorkflowDependencyResponse,
    WorkflowEventResponse,
    WorkflowExecutionResponse,
    WorkflowGraphResponse,
    WorkflowPlanResponse,
    WorkflowTaskResponse,
)
from app.schemas.reports import (
    ResearchRunRerunRequest,
    ResearchRunUpdateRequest,
    ResearchStatusSummaryResponse,
)
from app.services.audit import add_audit_event
from app.services.quality_service import persist_guardrail_result
from app.workers.tasks import execute_workflow_task


async def _validate_workspace_targets(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    payload: ResearchRunCreateRequest,
) -> None:
    if payload.target_company_id is not None:
        exists = await db.scalar(
            select(Company.id).where(
                Company.workspace_id == workspace_id,
                Company.id == payload.target_company_id,
            )
        )
        if exists is None:
            raise AppException(
                "Target company not found in workspace",
                status_code=404,
                code="target_company_not_found",
            )

    if payload.target_portfolio_id is not None:
        exists = await db.scalar(
            select(Portfolio.id).where(
                Portfolio.workspace_id == workspace_id,
                Portfolio.id == payload.target_portfolio_id,
            )
        )
        if exists is None:
            raise AppException(
                "Target portfolio not found in workspace",
                status_code=404,
                code="target_portfolio_not_found",
            )

    if payload.evidence_ids:
        requested = set(payload.evidence_ids)
        found = set(
            (
                await db.scalars(
                    select(EvidenceRecord.id).where(
                        EvidenceRecord.workspace_id == workspace_id,
                        EvidenceRecord.id.in_(requested),
                    )
                )
            ).all()
        )
        missing = requested - found
        if missing:
            raise AppException(
                "One or more evidence_ids do not belong to the active workspace",
                status_code=403,
                code="cross_workspace_evidence_reference",
            )

    if payload.calculation_ids:
        requested_calc = set(payload.calculation_ids)
        found_calc = set(
            (
                await db.scalars(
                    select(CalculationRecord.id).where(
                        CalculationRecord.workspace_id == workspace_id,
                        CalculationRecord.id.in_(requested_calc),
                    )
                )
            ).all()
        )
        missing_calc = requested_calc - found_calc
        if missing_calc:
            raise AppException(
                "One or more calculation_ids do not belong to the active workspace",
                status_code=403,
                code="cross_workspace_calculation_reference",
            )


async def build_run_detail_response(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    run: ResearchRun,
) -> ResearchRunDetailResponse:
    """Assemble full inspectable ResearchRunDetailResponse from persisted state."""
    plan = await OrchestrationRepository.get_latest_plan(
        db, workspace_id=workspace_id, run_id=run.id
    )
    execution = await OrchestrationRepository.get_latest_execution(
        db, workspace_id=workspace_id, run_id=run.id
    )
    tasks = await OrchestrationRepository.list_tasks(
        db,
        workspace_id=workspace_id,
        run_id=run.id,
        execution_id=execution.id if execution else None,
    )
    deps = (
        await OrchestrationRepository.list_dependencies(
            db, workspace_id=workspace_id, execution_id=execution.id
        )
        if execution
        else []
    )
    agent_execs = await OrchestrationRepository.list_agent_executions_for_run(
        db, workspace_id=workspace_id, run_id=run.id
    )
    outputs = await OrchestrationRepository.list_outputs(
        db, workspace_id=workspace_id, run_id=run.id
    )
    events, _ = await OrchestrationRepository.list_events(
        db, workspace_id=workspace_id, run_id=run.id, limit=500, offset=0
    )
    checkpoints = await OrchestrationRepository.list_checkpoints(
        db, workspace_id=workspace_id, run_id=run.id
    )
    enriched_runs = await enrich_run_responses(db, workspace_id=workspace_id, runs=[run])
    return ResearchRunDetailResponse(
        run=enriched_runs[0],
        plan=WorkflowPlanResponse.model_validate(plan) if plan else None,
        execution=WorkflowExecutionResponse.model_validate(execution) if execution else None,
        tasks=[WorkflowTaskResponse.model_validate(t) for t in tasks],
        dependencies=[WorkflowDependencyResponse.model_validate(d) for d in deps],
        agent_executions=[AgentExecutionResponse.model_validate(e) for e in agent_execs],
        outputs=[AgentOutputResponse.model_validate(o) for o in outputs],
        events=[WorkflowEventResponse.model_validate(ev) for ev in events],
        checkpoints=[ExecutionCheckpointResponse.model_validate(c) for c in checkpoints],
    )


async def create_research_run(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    payload: ResearchRunCreateRequest,
    registry: AgentRegistry,
    settings: Settings,
    llm_provider: LLMProvider | None,
    redis_client: aioredis.Redis | None,
    connection_manager: MCPConnectionManager | None,
    cache_manager: MCPCacheManager | None,
    telemetry: MCPTelemetryRegistry | None,
    session_factory: async_sessionmaker[AsyncSession] | None,
    request_id: str | None = None,
) -> ResearchRunDetailResponse:
    """Create, validate, plan, persist, and optionally execute a multi-agent research run."""
    idempotency_key = payload.idempotency_key or str(uuid4())
    existing = await OrchestrationRepository.get_run_by_idempotency(
        db, workspace_id=workspace_id, idempotency_key=idempotency_key
    )
    if existing is not None:
        return await build_run_detail_response(db, workspace_id=workspace_id, run=existing)

    await _validate_workspace_targets(db, workspace_id=workspace_id, payload=payload)
    await enforce_workspace_token_budget(db, workspace_id=workspace_id, settings=settings)

    guardrails_engine = GuardrailsEngine()
    input_guard = guardrails_engine.check_input(
        payload,
        GuardrailContext(
            workspace_id=workspace_id,
            user_id=user_id,
            workspace_owned_evidence_ids=set(payload.evidence_ids),
            workspace_owned_calculation_ids=set(payload.calculation_ids),
        ),
    )
    if not input_guard.allowed:
        await persist_guardrail_result(
            db,
            workspace_id=workspace_id,
            result=input_guard,
            actor_user_id=user_id,
        )
        add_audit_event(
            db,
            action="guardrail.input_blocked",
            outcome="denied",
            workspace_id=workspace_id,
            actor_user_id=user_id,
            resource_type="research_request",
            request_id=request_id,
            metadata={"rules": [v.rule_code for v in input_guard.blocking_violations]},
        )
        await db.commit()
        raise AppException(
            "; ".join(v.message for v in input_guard.blocking_violations),
            status_code=422,
            code="guardrail_input_blocked",
        )

    budget = payload.budget or ExecutionBudget(
        max_steps=settings.ORCHESTRATOR_DEFAULT_MAX_STEPS,
        max_duration_seconds=settings.ORCHESTRATOR_WORKFLOW_DEADLINE_SECONDS,
        max_cost_usd=settings.ORCHESTRATOR_DEFAULT_COST_BUDGET_USD,
        max_concurrency=settings.ORCHESTRATOR_WORKSPACE_CONCURRENCY,
    )
    planner = WorkflowPlanner(registry)
    preliminary_category = planner.classify_query(payload)
    run_id = uuid4()
    correlation_id = request_id or f"corr-{run_id}"
    context = ResearchContext(
        workspace_id=workspace_id,
        run_id=run_id,
        correlation_id=correlation_id,
        context_version=1,
        initiated_by_user_id=user_id,
        query=payload.query,
        research_category=preliminary_category,
        target_company_id=payload.target_company_id,
        target_portfolio_id=payload.target_portfolio_id,
        tickers=tuple(t.upper().strip() for t in payload.tickers if t.strip()),
        parameters=payload.parameters,
        evidence_ids=tuple(payload.evidence_ids),
        calculation_ids=tuple(payload.calculation_ids),
        execution_budget=budget,
    )

    run = ResearchRun(
        id=run_id,
        workspace_id=workspace_id,
        created_by=user_id,
        idempotency_key=idempotency_key,
        title=payload.title,
        parent_run_id=payload.parent_run_id,
        query=payload.query,
        research_category=str(preliminary_category),
        status=str(ResearchWorkflowStatus.CREATED),
        target_company_id=payload.target_company_id,
        target_portfolio_id=payload.target_portfolio_id,
        context_version=1,
        research_context=context.model_dump(mode="json"),
        execution_budget=budget.model_dump(mode="json"),
    )
    db.add(run)
    await db.flush()
    if input_guard.warnings:
        await persist_guardrail_result(
            db,
            workspace_id=workspace_id,
            result=input_guard,
            research_id=run.id,
            actor_user_id=user_id,
        )

    manager = ExecutionManager(
        registry=registry,
        settings=settings,
        llm_provider=llm_provider,
        redis_client=redis_client,
        connection_manager=connection_manager,
        cache_manager=cache_manager,
        telemetry=telemetry,
    )
    await manager.emit_event(
        db,
        workspace_id=workspace_id,
        run_id=run.id,
        correlation_id=correlation_id,
        event_type="workflow.created",
        to_state=str(ResearchWorkflowStatus.CREATED),
        actor_type="user",
        actor_id=str(user_id),
    )
    await manager.transition_workflow(
        db,
        run=run,
        execution=None,
        to_state=ResearchWorkflowStatus.VALIDATING,
        correlation_id=correlation_id,
        actor_id=str(user_id),
    )
    await manager.transition_workflow(
        db,
        run=run,
        execution=None,
        to_state=ResearchWorkflowStatus.PLANNING,
        correlation_id=correlation_id,
        actor_id=str(user_id),
    )

    try:
        planned = planner.build_plan(payload, budget=budget)
    except DAGValidationError as exc:
        raise AppException(
            str(exc),
            status_code=400,
            code="invalid_workflow_plan",
        ) from exc

    reg_rows = await registry.ensure_seeded_in_db(db)
    reg_by_type_ver = {(r.agent_type, r.version): r.id for r in reg_rows}

    plan = WorkflowPlan(
        id=uuid4(),
        workspace_id=workspace_id,
        run_id=run.id,
        plan_version=1,
        research_category=str(planned.research_category),
        planner_mode=planned.planner_mode,
        selected_agents=planned.selected_agents,
        skipped_agents=planned.skipped_agents,
        selection_rationale=planned.selection_rationale,
        dag_definition={
            "nodes": [t.model_dump(mode="json") for t in planned.tasks],
            "edges": [e.model_dump(mode="json") for e in planned.dependencies],
            "topological_order": planned.dag.topological_order,
            "execution_batches": planned.dag.execution_batches,
        },
        validation_status="valid",
        created_by=user_id,
    )
    db.add(plan)
    await db.flush()

    deadline = datetime.now(tz=UTC) + timedelta(seconds=budget.max_duration_seconds)
    execution = WorkflowExecution(
        id=uuid4(),
        workspace_id=workspace_id,
        run_id=run.id,
        plan_id=plan.id,
        status=str(ResearchWorkflowStatus.PLANNING),
        scheduler_config={
            "max_concurrency": budget.max_concurrency,
            "max_steps": budget.max_steps,
            "max_duration_seconds": budget.max_duration_seconds,
        },
        max_concurrency=budget.max_concurrency,
        total_steps=len(planned.tasks),
        correlation_id=correlation_id,
        deadline_at=deadline,
    )
    db.add(execution)
    await db.flush()

    task_id_by_key: dict[str, UUID] = {}
    for node in planned.tasks:
        task_id = uuid4()
        task_id_by_key[node.task_key] = task_id
        task_row = WorkflowTask(
            id=task_id,
            workspace_id=workspace_id,
            execution_id=execution.id,
            run_id=run.id,
            task_key=node.task_key,
            agent_registration_id=reg_by_type_ver.get((str(node.agent_type), node.agent_version)),
            agent_type=str(node.agent_type),
            agent_version=node.agent_version,
            status=str(AgentExecutionStatus.PENDING),
            is_optional=node.is_optional,
            attempt_count=0,
            max_retries=node.max_retries,
            timeout_seconds=node.timeout_seconds,
            priority=node.priority,
            task_config=node.task_config,
        )
        db.add(task_row)
    await db.flush()

    for edge in planned.dependencies:
        dep_row = WorkflowDependency(
            id=uuid4(),
            workspace_id=workspace_id,
            execution_id=execution.id,
            upstream_task_id=task_id_by_key[edge.upstream_task_key],
            downstream_task_id=task_id_by_key[edge.downstream_task_key],
            dependency_type=str(edge.dependency_type),
        )
        db.add(dep_row)
    await db.flush()

    await manager.transition_workflow(
        db,
        run=run,
        execution=execution,
        to_state=ResearchWorkflowStatus.QUEUED,
        correlation_id=correlation_id,
        actor_id=str(user_id),
    )

    add_audit_event(
        db,
        action="research.run.created",
        outcome="success",
        actor_user_id=user_id,
        workspace_id=workspace_id,
        resource_type="research_run",
        resource_id=str(run.id),
        request_id=correlation_id,
        metadata={
            "research_category": str(planned.research_category),
            "selected_agents": planned.selected_agents,
            "dispatch_to_celery": payload.dispatch_to_celery,
        },
    )

    await db.commit()
    await set_db_tenant_context(db, user_id=user_id, workspace_id=workspace_id)

    trace_id = trace_id_var.get()
    if payload.dispatch_to_celery:
        execute_workflow_task.delay(
            str(workspace_id),
            str(run.id),
            str(execution.id),
            str(user_id),
            trace_id=trace_id,
        )
    elif payload.execute_immediately:
        with bind_observability_context(
            workspace_id=workspace_id,
            research_id=run.id,
            workflow_id=execution.id,
            trace_id=trace_id,
        ):
            await manager.execute_workflow(
                db,
                run=run,
                plan=plan,
                execution=execution,
                session_factory=session_factory,
                actor_user_id=user_id,
            )
            RESEARCH_WORKFLOWS_TOTAL.labels(
                research_category=str(run.research_category),
                status=str(execution.status),
            ).inc()

    return await build_run_detail_response(db, workspace_id=workspace_id, run=run)


async def cancel_research_run(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    run_id: UUID,
    reason: str,
    registry: AgentRegistry,
    settings: Settings,
    request_id: str | None = None,
) -> ResearchRunDetailResponse:
    """Cancel an active research workflow run cleanly and transition pending tasks."""
    run = await OrchestrationRepository.get_run(db, workspace_id=workspace_id, run_id=run_id)
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")

    current_status = ResearchWorkflowStatus(run.status)
    if current_status in TERMINAL_WORKFLOW_STATUSES:
        raise AppException(
            f"Cannot cancel workflow already in terminal state {current_status!r}",
            status_code=409,
            code="workflow_already_terminal",
        )

    execution = await OrchestrationRepository.get_latest_execution(
        db, workspace_id=workspace_id, run_id=run.id
    )
    correlation_id = execution.correlation_id if execution else (request_id or f"corr-{run.id}")
    manager = ExecutionManager(registry=registry, settings=settings)

    run.cancelled_by = user_id
    await manager.transition_workflow(
        db,
        run=run,
        execution=execution,
        to_state=ResearchWorkflowStatus.CANCELLED,
        correlation_id=correlation_id,
        actor_type="user",
        actor_id=str(user_id),
        error_category=OrchestrationFailureCategory.CANCELLED,
        error_message=reason,
        payload={"reason": reason},
    )

    if execution is not None:
        tasks = await OrchestrationRepository.list_tasks(
            db, workspace_id=workspace_id, run_id=run.id, execution_id=execution.id
        )
        for task in tasks:
            if task.status in (
                str(AgentExecutionStatus.PENDING),
                str(AgentExecutionStatus.QUEUED),
                str(AgentExecutionStatus.RETRYING),
                str(AgentExecutionStatus.RUNNING),
            ):
                await manager.transition_task(
                    db,
                    task=task,
                    to_state=AgentExecutionStatus.CANCELLED,
                    correlation_id=correlation_id,
                    error_category=OrchestrationFailureCategory.CANCELLED,
                    error_message=reason,
                )

    add_audit_event(
        db,
        action="research.run.cancelled",
        outcome="success",
        actor_user_id=user_id,
        workspace_id=workspace_id,
        resource_type="research_run",
        resource_id=str(run.id),
        request_id=correlation_id,
        metadata={"reason": reason},
    )
    await db.commit()
    await set_db_tenant_context(db, user_id=user_id, workspace_id=workspace_id)
    return await build_run_detail_response(db, workspace_id=workspace_id, run=run)


async def get_workflow_graph(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    run_id: UUID,
) -> WorkflowGraphResponse:
    """Build inspectable DAG graph structure and execution batches for a research run."""
    run = await OrchestrationRepository.get_run(db, workspace_id=workspace_id, run_id=run_id)
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")
    execution = await OrchestrationRepository.get_latest_execution(
        db, workspace_id=workspace_id, run_id=run.id
    )
    tasks = await OrchestrationRepository.list_tasks(
        db,
        workspace_id=workspace_id,
        run_id=run.id,
        execution_id=execution.id if execution else None,
    )
    deps = (
        await OrchestrationRepository.list_dependencies(
            db, workspace_id=workspace_id, execution_id=execution.id
        )
        if execution
        else []
    )
    by_id = {t.id: t for t in tasks}
    nodes = [
        PlannedTaskNode(
            task_key=t.task_key,
            agent_type=t.agent_type,  # type: ignore[arg-type]
            agent_version=t.agent_version,
            is_optional=t.is_optional,
            priority=t.priority,
            max_retries=t.max_retries,
            timeout_seconds=t.timeout_seconds,
            task_config=dict(t.task_config or {}),
        )
        for t in tasks
    ]
    edges = [
        PlannedDependencyEdge(
            upstream_task_key=by_id[d.upstream_task_id].task_key,
            downstream_task_key=by_id[d.downstream_task_id].task_key,
            dependency_type=d.dependency_type,  # type: ignore[arg-type]
        )
        for d in deps
    ]
    dag = WorkflowDAG(nodes, edges)
    return WorkflowGraphResponse(
        run_id=run.id,
        execution_id=execution.id if execution else None,
        workflow_status=run.status,
        nodes=[WorkflowTaskResponse.model_validate(t) for t in tasks],
        edges=[WorkflowDependencyResponse.model_validate(d) for d in deps],
        topological_order=dag.topological_order,
        execution_batches=dag.execution_batches,
    )


async def register_agent_in_db(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    payload: AgentRegistrationCreateRequest,
) -> AgentRegistrationResponse:
    """Register or update an explicit versioned agent definition in the database catalog."""
    existing = await db.scalar(
        select(AgentRegistration).where(
            AgentRegistration.agent_type == str(payload.agent_type),
            AgentRegistration.version == payload.version,
        )
    )
    if existing is not None:
        raise AppException(
            f"Agent {payload.agent_type} version {payload.version} already exists",
            status_code=409,
            code="agent_version_exists",
        )
    row = AgentRegistration(
        id=uuid5(NAMESPACE_DNS, f"finpilot.agent.{payload.agent_type}.{payload.version}"),
        agent_name=payload.agent_name,
        agent_type=str(payload.agent_type),
        version=payload.version,
        description=payload.description,
        capabilities=list(payload.capabilities),
        allowed_tool_names=list(payload.allowed_tool_names),
        required_input_schema={"type": "AgentInput", "version": "1.0.0"},
        output_schema={"type": "AgentOutput", "version": "1.0.0"},
        default_timeout_seconds=payload.default_timeout_seconds,
        max_retries=payload.max_retries,
        is_restricted_external_tools=payload.is_restricted_external_tools,
        is_active=True,
    )
    db.add(row)
    await db.flush()
    add_audit_event(
        db,
        action="agent.registration.created",
        outcome="success",
        actor_user_id=user_id,
        workspace_id=workspace_id,
        resource_type="agent_registration",
        resource_id=str(row.id),
        metadata={"agent_type": row.agent_type, "version": row.version},
    )
    await db.commit()
    await set_db_tenant_context(db, user_id=user_id, workspace_id=workspace_id)
    return AgentRegistrationResponse.model_validate(row)


async def enrich_run_responses(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    runs: list[ResearchRun],
) -> list[ResearchRunResponse]:
    """Attach latest QA status and latest Report summary onto ResearchRunResponse items."""
    if not runs:
        return []
    run_ids = [r.id for r in runs]
    qa_rows = list(
        (
            await db.scalars(
                select(ResearchQAReport)
                .where(
                    ResearchQAReport.workspace_id == workspace_id,
                    ResearchQAReport.research_id.in_(run_ids),
                )
                .order_by(ResearchQAReport.qa_version.desc())
            )
        ).all()
    )
    qa_by_run: dict[UUID, str] = {}
    for q in qa_rows:
        qa_by_run.setdefault(q.research_id, q.qa_status)

    rep_rows = list(
        (
            await db.scalars(
                select(ResearchReport)
                .where(
                    ResearchReport.workspace_id == workspace_id,
                    ResearchReport.research_id.in_(run_ids),
                )
                .order_by(ResearchReport.created_at.desc())
            )
        ).all()
    )
    rep_by_run: dict[UUID, ResearchReport] = {}
    for rep in rep_rows:
        rep_by_run.setdefault(rep.research_id, rep)

    enriched: list[ResearchRunResponse] = []
    for r in runs:
        item = ResearchRunResponse.model_validate(r)
        item.qa_status = qa_by_run.get(r.id)
        rep = rep_by_run.get(r.id)
        if rep is not None:
            item.latest_report_id = rep.id
            item.latest_report_version = rep.latest_version
        enriched.append(item)
    return enriched


async def update_research_run(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    run_id: UUID,
    payload: ResearchRunUpdateRequest,
    request_id: str | None = None,
) -> ResearchRunResponse:
    """Rename or archive/unarchive a workspace research run without mutating completed outputs."""
    run = await OrchestrationRepository.get_run(db, workspace_id=workspace_id, run_id=run_id)
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")
    if payload.title is not None:
        run.title = payload.title.strip()
    if payload.is_archived is not None:
        run.is_archived = payload.is_archived
    run.updated_at = datetime.now(tz=UTC)
    add_audit_event(
        db,
        action="research.updated",
        outcome="success",
        workspace_id=workspace_id,
        actor_user_id=user_id,
        resource_type="research_run",
        resource_id=str(run.id),
        request_id=request_id,
        metadata={"title": run.title, "is_archived": run.is_archived},
    )
    await db.commit()
    await set_db_tenant_context(db, user_id=user_id, workspace_id=workspace_id)
    return (await enrich_run_responses(db, workspace_id=workspace_id, runs=[run]))[0]


async def build_research_status_summary(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    run_id: UUID,
) -> ResearchStatusSummaryResponse:
    """Assemble lightweight execution & QA summary for bounded frontend polling."""
    run = await OrchestrationRepository.get_run(db, workspace_id=workspace_id, run_id=run_id)
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")
    execution = await OrchestrationRepository.get_latest_execution(
        db, workspace_id=workspace_id, run_id=run.id
    )
    tasks = await OrchestrationRepository.list_tasks(
        db,
        workspace_id=workspace_id,
        run_id=run.id,
        execution_id=execution.id if execution else None,
    )
    qa_row = await db.scalar(
        select(ResearchQAReport)
        .where(
            ResearchQAReport.workspace_id == workspace_id,
            ResearchQAReport.research_id == run.id,
        )
        .order_by(ResearchQAReport.qa_version.desc())
    )
    is_terminal = ResearchWorkflowStatus(run.status) in TERMINAL_WORKFLOW_STATUSES
    return ResearchStatusSummaryResponse(
        run_id=run.id,
        workspace_id=workspace_id,
        title=run.title,
        status=run.status,
        research_category=run.research_category,
        is_terminal=is_terminal,
        completed_steps=execution.completed_steps if execution else 0,
        failed_steps=execution.failed_steps if execution else 0,
        skipped_steps=execution.skipped_steps if execution else 0,
        total_steps=execution.total_steps if execution else len(tasks),
        error_category=run.error_category,
        error_message=run.error_message,
        qa_status=qa_row.qa_status if qa_row else None,
        tasks=[
            {
                "task_key": t.task_key,
                "agent_type": t.agent_type,
                "status": t.status,
                "attempt_count": t.attempt_count,
                "is_optional": t.is_optional,
                "started_at": t.started_at.isoformat() if t.started_at else None,
                "completed_at": t.completed_at.isoformat() if t.completed_at else None,
                "last_error_message": t.last_error_message,
            }
            for t in tasks
        ],
        updated_at=run.updated_at,
    )


async def rerun_research_run(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    parent_run_id: UUID,
    payload: ResearchRunRerunRequest,
    registry: AgentRegistry,
    settings: Settings,
    llm_provider: LLMProvider | None,
    redis_client: aioredis.Redis | None,
    connection_manager: MCPConnectionManager | None,
    cache_manager: MCPCacheManager | None,
    telemetry: MCPTelemetryRegistry | None,
    session_factory: async_sessionmaker[AsyncSession] | None,
    request_id: str | None = None,
) -> ResearchRunDetailResponse:
    """Create a child research iteration linked to parent_run_id preserving full history."""
    parent = await OrchestrationRepository.get_run(
        db, workspace_id=workspace_id, run_id=parent_run_id
    )
    if parent is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")

    ctx = parent.research_context or {}
    merged_params = dict(ctx.get("parameters") or {})
    if payload.parameters:
        merged_params.update(payload.parameters)
    merged_params["iteration_reason"] = payload.reason

    create_req = ResearchRunCreateRequest(
        title=payload.title or parent.title,
        query=payload.query or parent.query,
        research_category=parent.research_category,  # type: ignore[arg-type]
        target_company_id=parent.target_company_id,
        target_portfolio_id=parent.target_portfolio_id,
        parent_run_id=parent.id,
        tickers=payload.tickers if payload.tickers is not None else list(ctx.get("tickers") or []),
        parameters=merged_params,
        evidence_ids=[UUID(str(x)) for x in (ctx.get("evidence_ids") or [])],
        calculation_ids=[UUID(str(x)) for x in (ctx.get("calculation_ids") or [])],
        execute_immediately=payload.execute_immediately,
    )
    return await create_research_run(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        payload=create_req,
        registry=registry,
        settings=settings,
        llm_provider=llm_provider,
        redis_client=redis_client,
        connection_manager=connection_manager,
        cache_manager=cache_manager,
        telemetry=telemetry,
        session_factory=session_factory,
        request_id=request_id,
    )
