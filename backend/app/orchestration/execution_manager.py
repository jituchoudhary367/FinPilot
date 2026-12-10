"""Durable ExecutionManager coordinating state machine, DAG waves, retries, and checkpoints."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.mcp_bridge import AgentMCPBridge
from app.agents.registry import AgentRegistry
from app.agents.runtime import AgentRuntime, AgentRuntimeOutcome
from app.core.config import Settings
from app.core.orchestration_types import (
    RETRYABLE_FAILURE_CATEGORIES,
    TERMINAL_WORKFLOW_STATUSES,
    AgentExecutionStatus,
    AgentType,
    DependencyType,
    OrchestrationFailureCategory,
    ResearchWorkflowStatus,
)
from app.db.session import set_db_tenant_context
from app.llm.base import LLMProvider
from app.mcp.cache import MCPCacheManager
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.models.orchestration import (
    AgentExecution,
    AgentOutputRecord,
    ExecutionCheckpoint,
    LLMExecutionRecord,
    ResearchRun,
    WorkflowDependency,
    WorkflowEvent,
    WorkflowExecution,
    WorkflowPlan,
    WorkflowTask,
)
from app.observability.metrics import AGENT_EXECUTIONS_TOTAL
from app.orchestration.collector import OutputCollector
from app.orchestration.dag import WorkflowDAG
from app.orchestration.scheduler import ExecutionScheduler
from app.orchestration.state_machine import assert_agent_transition, assert_workflow_transition
from app.qa.remediation import determine_remediation_action
from app.schemas.orchestration import (
    AgentInput,
    ExecutionBudget,
    PlannedDependencyEdge,
    PlannedTaskNode,
    ResearchContext,
    UpstreamOutputSummary,
    scrub_sensitive_data,
)
from app.services.quality_service import run_and_persist_research_qa


async def _commit_and_rebind(
    db: AsyncSession,
    *,
    user_id: UUID | None,
    workspace_id: UUID,
) -> None:
    """Commit transaction and immediately restore SET LOCAL RLS tenant context."""
    await db.commit()
    await set_db_tenant_context(db, user_id=user_id, workspace_id=workspace_id)


class ExecutionManager:
    """Coordinates durable workflow execution, checkpoints, retries, cancellation, and recovery."""

    def __init__(
        self,
        *,
        registry: AgentRegistry,
        settings: Settings,
        runtime: AgentRuntime | None = None,
        collector: OutputCollector | None = None,
        llm_provider: LLMProvider | None = None,
        redis_client: aioredis.Redis | None = None,
        connection_manager: MCPConnectionManager | None = None,
        cache_manager: MCPCacheManager | None = None,
        telemetry: MCPTelemetryRegistry | None = None,
    ) -> None:
        self.registry = registry
        self.settings = settings
        self.runtime = runtime or AgentRuntime()
        self.collector = collector or OutputCollector()
        self.llm_provider = llm_provider
        self.redis_client = redis_client
        self.connection_manager = connection_manager
        self.cache_manager = cache_manager
        self.telemetry = telemetry
        self.scheduler = ExecutionScheduler(
            max_workspace_concurrency=settings.ORCHESTRATOR_WORKSPACE_CONCURRENCY,
            max_global_concurrency=settings.ORCHESTRATOR_MAX_CONCURRENT_RUNS,
            redis_client=redis_client,
        )

    async def emit_event(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
        correlation_id: str,
        event_type: str,
        execution_id: UUID | None = None,
        task_id: UUID | None = None,
        agent_execution_id: UUID | None = None,
        from_state: str | None = None,
        to_state: str | None = None,
        actor_type: str = "system",
        actor_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> WorkflowEvent:
        """Append an auditable workflow state/execution event."""
        event = WorkflowEvent(
            id=uuid4(),
            workspace_id=workspace_id,
            run_id=run_id,
            execution_id=execution_id,
            task_id=task_id,
            agent_execution_id=agent_execution_id,
            event_type=event_type,
            from_state=from_state,
            to_state=to_state,
            actor_type=actor_type,
            actor_id=actor_id,
            correlation_id=correlation_id,
            payload=scrub_sensitive_data(payload or {}),
        )
        db.add(event)
        await db.flush()
        return event

    async def transition_workflow(
        self,
        db: AsyncSession,
        *,
        run: ResearchRun,
        execution: WorkflowExecution | None,
        to_state: ResearchWorkflowStatus,
        correlation_id: str,
        actor_type: str = "system",
        actor_id: str | None = None,
        payload: dict[str, Any] | None = None,
        error_category: OrchestrationFailureCategory | None = None,
        error_message: str | None = None,
    ) -> ResearchWorkflowStatus:
        """Strictly validate and persist a workflow state transition."""
        now = datetime.now(tz=UTC)
        from_state = ResearchWorkflowStatus(run.status)
        validated_target = assert_workflow_transition(from_state, to_state)
        run.status = str(validated_target)
        run.updated_at = now
        if validated_target == ResearchWorkflowStatus.RUNNING and run.started_at is None:
            run.started_at = now
        if validated_target in TERMINAL_WORKFLOW_STATUSES:
            run.completed_at = now
        if validated_target == ResearchWorkflowStatus.CANCELLED and run.cancelled_at is None:
            run.cancelled_at = now
        if error_category is not None:
            run.error_category = str(error_category)
        if error_message is not None:
            run.error_message = error_message

        if execution is not None:
            exec_from = ResearchWorkflowStatus(execution.status)
            assert_workflow_transition(exec_from, validated_target)
            execution.status = str(validated_target)
            execution.updated_at = now
            if validated_target == ResearchWorkflowStatus.RUNNING and execution.started_at is None:
                execution.started_at = now
            if validated_target in TERMINAL_WORKFLOW_STATUSES:
                execution.completed_at = now

        await self.emit_event(
            db,
            workspace_id=run.workspace_id,
            run_id=run.id,
            execution_id=execution.id if execution else None,
            correlation_id=correlation_id,
            event_type="workflow.state_changed",
            from_state=str(from_state),
            to_state=str(validated_target),
            actor_type=actor_type,
            actor_id=actor_id,
            payload=payload,
        )
        await db.flush()
        return validated_target

    async def transition_task(
        self,
        db: AsyncSession,
        *,
        task: WorkflowTask,
        to_state: AgentExecutionStatus,
        correlation_id: str,
        error_category: OrchestrationFailureCategory | None = None,
        error_message: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> AgentExecutionStatus:
        """Strictly validate and persist an individual WorkflowTask status change."""
        now = datetime.now(tz=UTC)
        from_state = AgentExecutionStatus(task.status)
        validated_target = assert_agent_transition(from_state, to_state)
        task.status = str(validated_target)
        task.updated_at = now
        if validated_target == AgentExecutionStatus.RUNNING and task.started_at is None:
            task.started_at = now
        if validated_target in (
            AgentExecutionStatus.SUCCEEDED,
            AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS,
            AgentExecutionStatus.FAILED,
            AgentExecutionStatus.BLOCKED,
            AgentExecutionStatus.SKIPPED,
            AgentExecutionStatus.CANCELLED,
            AgentExecutionStatus.TIMED_OUT,
        ):
            task.completed_at = now
            AGENT_EXECUTIONS_TOTAL.labels(
                agent_type=str(task.agent_type), status=str(validated_target)
            ).inc()
        if error_category is not None:
            task.last_error_category = str(error_category)
        if error_message is not None:
            task.last_error_message = error_message

        await self.emit_event(
            db,
            workspace_id=task.workspace_id,
            run_id=task.run_id,
            execution_id=task.execution_id,
            task_id=task.id,
            correlation_id=correlation_id,
            event_type="task.state_changed",
            from_state=str(from_state),
            to_state=str(validated_target),
            actor_type="scheduler",
            payload={"task_key": task.task_key, **(payload or {})},
        )
        await db.flush()
        return validated_target

    async def _write_checkpoint(
        self,
        db: AsyncSession,
        *,
        run: ResearchRun,
        execution: WorkflowExecution,
        tasks: list[WorkflowTask],
        sequence: int,
    ) -> ExecutionCheckpoint:
        completed = sorted(
            t.task_key
            for t in tasks
            if t.status
            in (
                str(AgentExecutionStatus.SUCCEEDED),
                str(AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS),
            )
        )
        failed = sorted(
            t.task_key
            for t in tasks
            if t.status
            in (
                str(AgentExecutionStatus.FAILED),
                str(AgentExecutionStatus.TIMED_OUT),
                str(AgentExecutionStatus.BLOCKED),
                str(AgentExecutionStatus.CANCELLED),
            )
        )
        skipped = sorted(t.task_key for t in tasks if t.status == str(AgentExecutionStatus.SKIPPED))
        pending = sorted(
            t.task_key
            for t in tasks
            if t.status
            in (
                str(AgentExecutionStatus.PENDING),
                str(AgentExecutionStatus.QUEUED),
                str(AgentExecutionStatus.RUNNING),
                str(AgentExecutionStatus.RETRYING),
            )
        )
        checkpoint = ExecutionCheckpoint(
            id=uuid4(),
            workspace_id=run.workspace_id,
            run_id=run.id,
            execution_id=execution.id,
            checkpoint_sequence=sequence,
            workflow_status=execution.status,
            completed_task_keys=completed,
            failed_task_keys=failed,
            skipped_task_keys=skipped,
            pending_task_keys=pending,
            state_snapshot={
                "completed_steps": len(completed),
                "failed_steps": len(failed),
                "skipped_steps": len(skipped),
                "total_steps": len(tasks),
            },
        )
        db.add(checkpoint)
        await db.flush()
        return checkpoint

    def _build_dag_from_records(
        self,
        tasks: list[WorkflowTask],
        deps: list[WorkflowDependency],
    ) -> WorkflowDAG:
        by_id = {t.id: t for t in tasks}
        nodes = [
            PlannedTaskNode(
                task_key=t.task_key,
                agent_type=AgentType(t.agent_type),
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
                dependency_type=DependencyType(d.dependency_type),
            )
            for d in deps
        ]
        return WorkflowDAG(nodes, edges)

    async def execute_workflow(
        self,
        db: AsyncSession,
        *,
        run: ResearchRun,
        plan: WorkflowPlan,
        execution: WorkflowExecution,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        actor_user_id: UUID | None = None,
    ) -> WorkflowExecution:
        """Run a planned workflow execution through DAG scheduling, validation, and checkpoints."""
        corr = execution.correlation_id
        effective_user_id = actor_user_id or run.created_by
        budget = ExecutionBudget.model_validate(run.execution_budget or {})

        # Advance cleanly to RUNNING if newly created/queued.
        if run.status == str(ResearchWorkflowStatus.QUEUED):
            await self.transition_workflow(
                db,
                run=run,
                execution=execution,
                to_state=ResearchWorkflowStatus.RUNNING,
                correlation_id=corr,
                actor_id=str(effective_user_id),
            )

        tasks = list(
            (
                await db.scalars(
                    select(WorkflowTask)
                    .where(
                        WorkflowTask.workspace_id == run.workspace_id,
                        WorkflowTask.execution_id == execution.id,
                    )
                    .order_by(WorkflowTask.priority.asc(), WorkflowTask.task_key.asc())
                )
            ).all()
        )
        deps = list(
            (
                await db.scalars(
                    select(WorkflowDependency).where(
                        WorkflowDependency.workspace_id == run.workspace_id,
                        WorkflowDependency.execution_id == execution.id,
                    )
                )
            ).all()
        )
        dag = self._build_dag_from_records(tasks, deps)
        tasks_by_key = {t.task_key: t for t in tasks}

        # Pre-existing validated outputs for recovery runs.
        existing_outputs = list(
            (
                await db.scalars(
                    select(AgentOutputRecord).where(
                        AgentOutputRecord.workspace_id == run.workspace_id,
                        AgentOutputRecord.execution_id == execution.id,
                    )
                )
            ).all()
        )
        upstream_summaries: dict[str, UpstreamOutputSummary] = {}
        tasks_by_id = {t.id: t for t in tasks}
        for rec in existing_outputs:
            t_node = tasks_by_id.get(rec.task_id)
            if t_node is not None:
                raw_meta = dict(rec.raw_payload or {})
                domain_data = raw_meta.get("domain_analysis") or (
                    raw_meta.get("metadata") or {}
                ).get("domain_analysis", {})
                upstream_summaries[t_node.task_key] = UpstreamOutputSummary(
                    task_key=t_node.task_key,
                    agent_type=rec.agent_type,
                    agent_version=rec.agent_version,
                    status=AgentExecutionStatus(t_node.status),
                    summary=rec.summary,
                    findings=list(rec.findings or []),
                    assumptions=list(rec.assumptions or []),
                    limitations=list(rec.limitations or []),
                    unresolved_questions=list(rec.unresolved_questions or []),
                    confidence_score=rec.confidence_score,
                    evidence_ids=[
                        UUID(str(ref["evidence_id"]))
                        for ref in list(rec.evidence_refs or [])
                        if isinstance(ref, dict) and ref.get("evidence_id")
                    ],
                    calculation_ids=[UUID(str(c)) for c in list(rec.calculation_refs or [])],
                    evidence_refs=[
                        ref for ref in list(rec.evidence_refs or []) if isinstance(ref, dict)
                    ],
                    domain_analysis=domain_data if isinstance(domain_data, dict) else {},
                )

        existing_ckpt_count = len(
            list(
                (
                    await db.scalars(
                        select(ExecutionCheckpoint.id).where(
                            ExecutionCheckpoint.workspace_id == run.workspace_id,
                            ExecutionCheckpoint.execution_id == execution.id,
                        )
                    )
                ).all()
            )
        )
        checkpoint_seq = existing_ckpt_count

        await _commit_and_rebind(db, user_id=effective_user_id, workspace_id=run.workspace_id)

        research_context = ResearchContext.model_validate(run.research_context)
        dispatched_attempts = sum(t.attempt_count for t in tasks)
        budget_exceeded_msg: str | None = None

        while True:
            # Refresh run status to honor asynchronous cancellation requests.
            await db.refresh(run)
            if run.status == str(ResearchWorkflowStatus.CANCELLED):
                for task in tasks:
                    if task.status in (
                        str(AgentExecutionStatus.PENDING),
                        str(AgentExecutionStatus.QUEUED),
                        str(AgentExecutionStatus.RETRYING),
                    ):
                        await self.transition_task(
                            db,
                            task=task,
                            to_state=AgentExecutionStatus.CANCELLED,
                            correlation_id=corr,
                            error_category=OrchestrationFailureCategory.CANCELLED,
                            error_message="Workflow cancelled prior to task start",
                        )
                break

            if execution.deadline_at and datetime.now(tz=UTC) > execution.deadline_at:
                budget_exceeded_msg = "Workflow deadline exceeded"
                for task in tasks:
                    if task.status in (
                        str(AgentExecutionStatus.PENDING),
                        str(AgentExecutionStatus.QUEUED),
                        str(AgentExecutionStatus.RETRYING),
                    ):
                        await self.transition_task(
                            db,
                            task=task,
                            to_state=AgentExecutionStatus.TIMED_OUT,
                            correlation_id=corr,
                            error_category=OrchestrationFailureCategory.TIMEOUT,
                            error_message=budget_exceeded_msg,
                        )
                break

            # Move any RETRYING tasks back to QUEUED cleanly before next readiness wave.
            for task in tasks:
                if task.status == str(AgentExecutionStatus.RETRYING):
                    await self.transition_task(
                        db,
                        task=task,
                        to_state=AgentExecutionStatus.QUEUED,
                        correlation_id=corr,
                    )

            status_map = {t.task_key: AgentExecutionStatus(t.status) for t in tasks}
            ready_keys, blocked_keys = dag.evaluate_pending_tasks(status_map)

            for bkey in blocked_keys:
                await self.transition_task(
                    db,
                    task=tasks_by_key[bkey],
                    to_state=AgentExecutionStatus.BLOCKED,
                    correlation_id=corr,
                    error_category=OrchestrationFailureCategory.DEPENDENCY_FAILED,
                    error_message="Required upstream dependency failed or was blocked",
                )

            if not ready_keys:
                break

            if dispatched_attempts + len(ready_keys) > budget.max_steps:
                budget_exceeded_msg = (
                    f"Execution step budget exceeded (max_steps={budget.max_steps})"
                )
                for key in ready_keys:
                    await self.transition_task(
                        db,
                        task=tasks_by_key[key],
                        to_state=AgentExecutionStatus.FAILED,
                        correlation_id=corr,
                        error_category=OrchestrationFailureCategory.RESOURCE_LIMIT_EXCEEDED,
                        error_message=budget_exceeded_msg,
                    )
                break

            # Order & prepare current parallel wave.
            ordered_ready = self.scheduler.compute_fair_priority_order(
                ready_keys,
                priorities={k: tasks_by_key[k].priority for k in ready_keys},
                attempts={k: tasks_by_key[k].attempt_count for k in ready_keys},
            )

            wave_specs: dict[str, tuple[WorkflowTask, AgentExecution, AgentInput]] = {}
            for key in ordered_ready:
                task = tasks_by_key[key]
                if task.status == str(AgentExecutionStatus.PENDING):
                    await self.transition_task(
                        db,
                        task=task,
                        to_state=AgentExecutionStatus.QUEUED,
                        correlation_id=corr,
                    )
                task.attempt_count += 1
                dispatched_attempts += 1
                attempt_no = task.attempt_count
                await self.transition_task(
                    db,
                    task=task,
                    to_state=AgentExecutionStatus.RUNNING,
                    correlation_id=corr,
                    payload={"attempt_number": attempt_no},
                )

                up_map = {
                    edge.upstream_task_key: upstream_summaries[edge.upstream_task_key]
                    for edge in dag.upstream_of.get(key, [])
                    if edge.upstream_task_key in upstream_summaries
                }
                agent = self.registry.get(AgentType(task.agent_type), task.agent_version)
                task_cfg = dict(task.task_config or {})
                mcp_reqs = list(task_cfg.pop("mcp_tool_requests", []) or [])
                input_params = {
                    **dict(research_context.parameters),
                    **task_cfg,
                }
                agent_input = AgentInput(
                    workspace_id=run.workspace_id,
                    run_id=run.id,
                    execution_id=execution.id,
                    task_id=task.id,
                    attempt_number=attempt_no,
                    correlation_id=corr,
                    task_key=task.task_key,
                    agent_type=AgentType(task.agent_type),
                    agent_version=task.agent_version,
                    research_context=research_context,
                    upstream_outputs=up_map,
                    allowed_tools=list(agent.spec.allowed_tool_names),
                    timeout_seconds=task.timeout_seconds,
                    input_parameters=input_params,
                    mcp_tool_requests=mcp_reqs,
                )
                idempotency_key = f"{task.id}:attempt:{attempt_no}"
                exec_attempt = AgentExecution(
                    id=uuid4(),
                    workspace_id=run.workspace_id,
                    run_id=run.id,
                    execution_id=execution.id,
                    task_id=task.id,
                    agent_registration_id=task.agent_registration_id,
                    agent_type=task.agent_type,
                    agent_version=task.agent_version,
                    attempt_number=attempt_no,
                    status=str(AgentExecutionStatus.RUNNING),
                    idempotency_key=idempotency_key,
                    input_payload=agent_input.model_dump(mode="json"),
                    execution_metadata={},
                    started_at=datetime.now(tz=UTC),
                    worker_id="finpilot-orchestrator",
                )
                db.add(exec_attempt)
                await db.flush()
                wave_specs[key] = (task, exec_attempt, agent_input)

            execution.active_step_count = len(ordered_ready)
            await _commit_and_rebind(db, user_id=effective_user_id, workspace_id=run.workspace_id)

            async def _execute_one_slot(
                key: str,
                _wave_specs: dict[
                    str, tuple[WorkflowTask, AgentExecution, AgentInput]
                ] = wave_specs,
            ) -> AgentRuntimeOutcome:
                task, _exec_attempt, agent_input = _wave_specs[key]
                agent = self.registry.get(AgentType(task.agent_type), task.agent_version)
                if session_factory is not None:
                    async with session_factory() as task_db:
                        await set_db_tenant_context(
                            task_db, user_id=effective_user_id, workspace_id=run.workspace_id
                        )
                        bridge = AgentMCPBridge(
                            db=task_db,
                            workspace_id=run.workspace_id,
                            caller_user_id=effective_user_id,
                            agent_type=agent.spec.agent_type,
                            allowed_tool_names=agent.spec.allowed_tool_names,
                            is_restricted_external_tools=agent.spec.is_restricted_external_tools,
                            settings=self.settings,
                            redis_client=self.redis_client,
                            connection_manager=self.connection_manager,
                            cache_manager=self.cache_manager,
                            telemetry=self.telemetry,
                            correlation_id=corr,
                        )
                        return await self.runtime.execute_agent(
                            agent,
                            agent_input,
                            mcp_bridge=bridge,
                            llm_provider=self.llm_provider,
                        )
                return await self.runtime.execute_agent(
                    agent,
                    agent_input,
                    mcp_bridge=None,
                    llm_provider=self.llm_provider,
                )

            slot_results = await self.scheduler.run_batch(
                workspace_id=run.workspace_id,
                task_keys=ordered_ready,
                concurrency_limit=execution.max_concurrency,
                worker_fn=_execute_one_slot,
            )

            execution.active_step_count = 0
            retry_sleep_needed = False

            for slot in slot_results:
                task, exec_attempt, _agent_input = wave_specs[slot.task_key]
                outcome = slot.result
                now = datetime.now(tz=UTC)
                exec_attempt.completed_at = now
                exec_attempt.duration_ms = outcome.duration_ms
                exec_attempt.execution_metadata = scrub_sensitive_data(outcome.execution_metadata)
                exec_attempt.updated_at = now

                if outcome.output is not None and outcome.status in (
                    AgentExecutionStatus.SUCCEEDED,
                    AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS,
                ):
                    validation = await self.collector.validate_and_collect(
                        db,
                        workspace_id=run.workspace_id,
                        agent_execution_id=exec_attempt.id,
                        raw_output=outcome.output,
                    )
                    if validation.is_valid and validation.validated_output is not None:
                        vout = validation.validated_output
                        exec_attempt.status = str(outcome.status)
                        final_task_status = (
                            AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS
                            if outcome.status == AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS
                            or validation.validation_status == "validated_with_warnings"
                            else AgentExecutionStatus.SUCCEEDED
                        )
                        await self.transition_task(
                            db,
                            task=task,
                            to_state=final_task_status,
                            correlation_id=corr,
                            payload={"attempt_number": exec_attempt.attempt_number},
                        )
                        out_rec = AgentOutputRecord(
                            id=uuid4(),
                            workspace_id=run.workspace_id,
                            run_id=run.id,
                            execution_id=execution.id,
                            task_id=task.id,
                            agent_execution_id=exec_attempt.id,
                            agent_type=str(vout.agent_type),
                            agent_version=vout.agent_version,
                            output_schema_version=vout.output_schema_version,
                            summary=vout.summary,
                            findings=[f.model_dump(mode="json") for f in vout.findings],
                            assumptions=list(vout.assumptions),
                            limitations=list(vout.limitations),
                            unresolved_questions=list(vout.unresolved_questions),
                            evidence_refs=[e.model_dump(mode="json") for e in vout.evidence_refs],
                            calculation_refs=[str(cid) for cid in vout.calculation_refs],
                            confidence_score=vout.confidence_score,
                            confidence_rationale=vout.confidence_rationale,
                            validation_status=validation.validation_status,
                            validation_warnings=validation.warnings,
                            validation_errors=validation.errors,
                            raw_payload=scrub_sensitive_data(vout.model_dump(mode="json")),
                        )
                        db.add(out_rec)

                        if vout.llm_usage:
                            prompt_t = int(vout.llm_usage.get("prompt_tokens", 0))
                            comp_t = int(vout.llm_usage.get("completion_tokens", 0))
                            total_t = int(vout.llm_usage.get("total_tokens", prompt_t + comp_t))
                            cost = Decimal(str(vout.llm_usage.get("estimated_cost_usd", "0")))
                            llm_rec = LLMExecutionRecord(
                                id=uuid4(),
                                workspace_id=run.workspace_id,
                                run_id=run.id,
                                agent_execution_id=exec_attempt.id,
                                provider=str(vout.llm_usage.get("provider", "mock")),
                                model=str(vout.llm_usage.get("model", "unknown")),
                                prompt_template_version=str(
                                    vout.llm_usage.get("prompt_template_version", "1.0.0")
                                ),
                                fallback_used=bool(vout.llm_usage.get("fallback_used", False)),
                                fallback_from_provider=vout.llm_usage.get("fallback_from_provider"),
                                fallback_from_model=vout.llm_usage.get("fallback_from_model"),
                                status="succeeded",
                                prompt_tokens=prompt_t,
                                completion_tokens=comp_t,
                                total_tokens=total_t,
                                estimated_cost_usd=cost,
                                latency_ms=int(vout.llm_usage.get("latency_ms", 0)),
                                request_metadata={"task_key": task.task_key},
                            )
                            db.add(llm_rec)
                            execution.total_prompt_tokens += prompt_t
                            execution.total_completion_tokens += comp_t
                            execution.total_cost_usd = Decimal(execution.total_cost_usd) + cost

                        upstream_summaries[task.task_key] = UpstreamOutputSummary(
                            task_key=task.task_key,
                            agent_type=str(vout.agent_type),
                            agent_version=vout.agent_version,
                            status=final_task_status,
                            summary=vout.summary,
                            findings=vout.findings,
                            assumptions=vout.assumptions,
                            limitations=vout.limitations,
                            unresolved_questions=vout.unresolved_questions,
                            confidence_score=vout.confidence_score,
                            evidence_ids=[
                                ref.evidence_id
                                for ref in vout.evidence_refs
                                if ref.evidence_id is not None
                            ],
                            calculation_ids=vout.calculation_refs,
                            evidence_refs=vout.evidence_refs,
                            domain_analysis=(
                                vout.domain_analysis
                                or dict(vout.metadata.get("domain_analysis") or {})
                            ),
                        )
                        continue

                    # Output collector rejected output -> classify failure cleanly.
                    outcome.failure_category = (
                        validation.failure_category or OrchestrationFailureCategory.VALIDATION_ERROR
                    )
                    outcome.error_message = "; ".join(validation.errors)
                    outcome.status = AgentExecutionStatus.FAILED

                # Failure/timeout branch with structured retry policy.
                failure_cat = (
                    outcome.failure_category or OrchestrationFailureCategory.INTERNAL_ERROR
                )
                err_msg = outcome.error_message or "Agent execution failed"
                can_retry = (
                    failure_cat in RETRYABLE_FAILURE_CATEGORIES
                    and task.attempt_count <= task.max_retries
                )
                exec_attempt.failure_category = str(failure_cat)
                exec_attempt.error_message = err_msg
                exec_attempt.retry_scheduled = can_retry
                exec_attempt.status = str(
                    AgentExecutionStatus.TIMED_OUT
                    if outcome.status == AgentExecutionStatus.TIMED_OUT
                    else AgentExecutionStatus.FAILED
                )

                if outcome.status == AgentExecutionStatus.TIMED_OUT:
                    await self.transition_task(
                        db,
                        task=task,
                        to_state=AgentExecutionStatus.TIMED_OUT,
                        correlation_id=corr,
                        error_category=failure_cat,
                        error_message=err_msg,
                    )

                if can_retry:
                    retry_sleep_needed = True
                    await self.transition_task(
                        db,
                        task=task,
                        to_state=AgentExecutionStatus.RETRYING,
                        correlation_id=corr,
                        error_category=failure_cat,
                        error_message=err_msg,
                        payload={"next_attempt": task.attempt_count + 1},
                    )
                elif outcome.status != AgentExecutionStatus.TIMED_OUT:
                    await self.transition_task(
                        db,
                        task=task,
                        to_state=AgentExecutionStatus.FAILED,
                        correlation_id=corr,
                        error_category=failure_cat,
                        error_message=err_msg,
                    )

            execution.completed_steps = sum(
                1
                for t in tasks
                if t.status
                in (
                    str(AgentExecutionStatus.SUCCEEDED),
                    str(AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS),
                )
            )
            execution.failed_steps = sum(
                1
                for t in tasks
                if t.status
                in (
                    str(AgentExecutionStatus.FAILED),
                    str(AgentExecutionStatus.TIMED_OUT),
                    str(AgentExecutionStatus.BLOCKED),
                    str(AgentExecutionStatus.CANCELLED),
                )
            )
            execution.skipped_steps = sum(
                1 for t in tasks if t.status == str(AgentExecutionStatus.SKIPPED)
            )

            checkpoint_seq += 1
            await self._write_checkpoint(
                db,
                run=run,
                execution=execution,
                tasks=tasks,
                sequence=checkpoint_seq,
            )
            await _commit_and_rebind(db, user_id=effective_user_id, workspace_id=run.workspace_id)

            if retry_sleep_needed and self.settings.ORCHESTRATOR_RETRY_BACKOFF_SECONDS > 0:
                await asyncio.sleep(self.settings.ORCHESTRATOR_RETRY_BACKOFF_SECONDS)

        # Finalization stage transitions.
        await db.refresh(run)
        if run.status == str(ResearchWorkflowStatus.CANCELLED):
            execution.completed_at = datetime.now(tz=UTC)
            await _commit_and_rebind(db, user_id=effective_user_id, workspace_id=run.workspace_id)
            return execution

        await self.transition_workflow(
            db,
            run=run,
            execution=execution,
            to_state=ResearchWorkflowStatus.COLLECTING_RESULTS,
            correlation_id=corr,
        )
        await self.transition_workflow(
            db,
            run=run,
            execution=execution,
            to_state=ResearchWorkflowStatus.VALIDATING_EVIDENCE,
            correlation_id=corr,
        )
        has_synthesis = any(
            t.agent_type == str(AgentType.INVESTMENT_COMMITTEE)
            and t.status
            in (
                str(AgentExecutionStatus.SUCCEEDED),
                str(AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS),
            )
            for t in tasks
        )
        if has_synthesis:
            await self.transition_workflow(
                db,
                run=run,
                execution=execution,
                to_state=ResearchWorkflowStatus.SYNTHESIZING,
                correlation_id=corr,
            )
        await self.transition_workflow(
            db,
            run=run,
            execution=execution,
            to_state=ResearchWorkflowStatus.EVALUATING,
            correlation_id=corr,
        )

        qa_row, qa_eval = await run_and_persist_research_qa(
            db,
            workspace_id=run.workspace_id,
            run=run,
            execution=execution,
            tasks=tasks,
            actor_user_id=effective_user_id,
        )
        await self.emit_event(
            db,
            workspace_id=run.workspace_id,
            run_id=run.id,
            execution_id=execution.id,
            correlation_id=corr,
            event_type="workflow.qa_evaluated",
            actor_id=str(effective_user_id) if effective_user_id else None,
            payload={
                "qa_id": str(qa_row.id),
                "qa_version": qa_row.qa_version,
                "qa_status": str(qa_eval.qa_status),
                "hard_failure_count": len(qa_eval.hard_failures),
                "warning_count": len(qa_eval.warnings),
            },
        )
        remediation = determine_remediation_action(qa_eval, current_qa_version=qa_row.qa_version)

        required_failures = [
            t
            for t in tasks
            if not t.is_optional
            and t.status
            in (
                str(AgentExecutionStatus.FAILED),
                str(AgentExecutionStatus.TIMED_OUT),
                str(AgentExecutionStatus.BLOCKED),
                str(AgentExecutionStatus.CANCELLED),
            )
        ]
        optional_failures = [
            t
            for t in tasks
            if t.is_optional
            and t.status
            in (
                str(AgentExecutionStatus.FAILED),
                str(AgentExecutionStatus.TIMED_OUT),
                str(AgentExecutionStatus.BLOCKED),
                str(AgentExecutionStatus.SKIPPED),
            )
        ]

        if budget_exceeded_msg or required_failures:
            top_err = budget_exceeded_msg or (
                required_failures[0].last_error_message or "Required workflow task failed"
            )
            top_cat = (
                OrchestrationFailureCategory(required_failures[0].last_error_category)
                if required_failures and required_failures[0].last_error_category
                else OrchestrationFailureCategory.TIMEOUT
                if budget_exceeded_msg and "deadline" in budget_exceeded_msg.lower()
                else OrchestrationFailureCategory.RESOURCE_LIMIT_EXCEEDED
            )
            await self.transition_workflow(
                db,
                run=run,
                execution=execution,
                to_state=ResearchWorkflowStatus.FAILED,
                correlation_id=corr,
                error_category=top_cat,
                error_message=top_err,
            )
        elif optional_failures:
            await self.transition_workflow(
                db,
                run=run,
                execution=execution,
                to_state=ResearchWorkflowStatus.PARTIALLY_COMPLETED,
                correlation_id=corr,
                payload={"optional_failed_keys": [t.task_key for t in optional_failures]},
            )
        elif remediation.should_block_output:
            await self.transition_workflow(
                db,
                run=run,
                execution=execution,
                to_state=ResearchWorkflowStatus.REJECTED,
                correlation_id=corr,
                error_category=OrchestrationFailureCategory.VALIDATION_ERROR,
                error_message=remediation.reason,
                payload={"qa_id": str(qa_row.id), "qa_status": str(qa_eval.qa_status)},
            )
        else:
            await self.transition_workflow(
                db,
                run=run,
                execution=execution,
                to_state=ResearchWorkflowStatus.COMPLETED,
                correlation_id=corr,
            )

        checkpoint_seq += 1
        await self._write_checkpoint(
            db,
            run=run,
            execution=execution,
            tasks=tasks,
            sequence=checkpoint_seq,
        )
        await _commit_and_rebind(db, user_id=effective_user_id, workspace_id=run.workspace_id)
        return execution
