"""Idempotent Celery background tasks executing and recovering multi-agent workflows."""

import asyncio
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import select

from app.agents.registry import build_default_agent_registry
from app.core.config import Settings, get_settings
from app.core.orchestration_types import (
    TERMINAL_WORKFLOW_STATUSES,
    AgentExecutionStatus,
    ResearchWorkflowStatus,
)
from app.db.session import create_db_engine, create_session_factory, set_db_tenant_context
from app.llm.providers import build_llm_provider
from app.mcp.cache import MCPCacheManager
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.models.orchestration import ResearchRun, WorkflowExecution, WorkflowPlan, WorkflowTask
from app.observability.context import bind_observability_context
from app.observability.metrics import RESEARCH_WORKFLOWS_TOTAL
from app.orchestration.execution_manager import ExecutionManager
from app.workers.celery_app import celery_app


async def execute_workflow_async(
    *,
    workspace_id: UUID,
    run_id: UUID,
    execution_id: UUID,
    actor_user_id: UUID | None = None,
    settings: Settings | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Execute or recover a persisted workflow execution cleanly inside an async worker loop."""
    settings = settings or get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    redis_client = aioredis.from_url(settings.effective_redis_url, decode_responses=True)
    registry = build_default_agent_registry()
    llm_provider = build_llm_provider(settings)
    connection_manager = MCPConnectionManager(settings)
    manager = ExecutionManager(
        registry=registry,
        settings=settings,
        llm_provider=llm_provider,
        redis_client=redis_client,
        connection_manager=connection_manager,
        cache_manager=MCPCacheManager(redis_client),
        telemetry=MCPTelemetryRegistry(),
    )

    try:
        with bind_observability_context(
            trace_id=trace_id,
            workspace_id=workspace_id,
            research_id=run_id,
            workflow_id=execution_id,
        ):
            async with session_factory() as db:
                await set_db_tenant_context(db, user_id=actor_user_id, workspace_id=workspace_id)
                run = await db.scalar(
                    select(ResearchRun).where(
                        ResearchRun.workspace_id == workspace_id,
                        ResearchRun.id == run_id,
                    )
                )
                execution = await db.scalar(
                    select(WorkflowExecution).where(
                        WorkflowExecution.workspace_id == workspace_id,
                        WorkflowExecution.id == execution_id,
                    )
                )
                if run is None or execution is None:
                    return {"status": "not_found", "run_id": str(run_id)}

                # Idempotent guard: already terminal runs return without duplicating work.
                if ResearchWorkflowStatus(execution.status) in TERMINAL_WORKFLOW_STATUSES:
                    return {
                        "status": execution.status,
                        "run_id": str(run.id),
                        "execution_id": str(execution.id),
                        "idempotent_noop": True,
                    }

                plan = await db.scalar(
                    select(WorkflowPlan).where(
                        WorkflowPlan.workspace_id == workspace_id,
                        WorkflowPlan.id == execution.plan_id,
                    )
                )
                if plan is None:
                    return {"status": "plan_missing", "run_id": str(run.id)}

                # Worker-restart recovery: reset stale in-flight RUNNING tasks back to QUEUED.
                stale_tasks = list(
                    (
                        await db.scalars(
                            select(WorkflowTask).where(
                                WorkflowTask.workspace_id == workspace_id,
                                WorkflowTask.execution_id == execution.id,
                                WorkflowTask.status == str(AgentExecutionStatus.RUNNING),
                            )
                        )
                    ).all()
                )
                for task in stale_tasks:
                    task.status = str(AgentExecutionStatus.QUEUED)
                    await manager.emit_event(
                        db,
                        workspace_id=workspace_id,
                        run_id=run.id,
                        execution_id=execution.id,
                        task_id=task.id,
                        correlation_id=execution.correlation_id,
                        event_type="worker.recovered_stale_task",
                        from_state=str(AgentExecutionStatus.RUNNING),
                        to_state=str(AgentExecutionStatus.QUEUED),
                        actor_type="worker",
                        payload={"task_key": task.task_key},
                    )
                await db.flush()

                await manager.execute_workflow(
                    db,
                    run=run,
                    plan=plan,
                    execution=execution,
                    session_factory=session_factory,
                    actor_user_id=actor_user_id or run.created_by,
                )
                RESEARCH_WORKFLOWS_TOTAL.labels(
                    research_category=str(run.research_category),
                    status=str(execution.status),
                ).inc()
                return {
                    "status": execution.status,
                    "run_id": str(run.id),
                    "execution_id": str(execution.id),
                    "completed_steps": execution.completed_steps,
                    "failed_steps": execution.failed_steps,
                }
    finally:
        await connection_manager.shutdown_all()
        await redis_client.aclose()
        await engine.dispose()


@celery_app.task(
    name="finpilot.orchestrator.execute_workflow",
    bind=True,
    acks_late=True,
    max_retries=2,
)
def execute_workflow_task(
    self: Any,
    workspace_id: str,
    run_id: str,
    execution_id: str,
    actor_user_id: str | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Celery entrypoint for durable, idempotent workflow execution and recovery."""
    del self
    return asyncio.run(
        execute_workflow_async(
            workspace_id=UUID(workspace_id),
            run_id=UUID(run_id),
            execution_id=UUID(execution_id),
            actor_user_id=UUID(actor_user_id) if actor_user_id else None,
            trace_id=trace_id,
        )
    )
