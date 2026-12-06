"""Workspace-scoped repositories for Phase 6 agent orchestration and execution traces."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.orchestration import (
    AgentExecution,
    AgentOutputRecord,
    AgentRegistration,
    ExecutionCheckpoint,
    LLMExecutionRecord,
    ResearchRun,
    WorkflowDependency,
    WorkflowEvent,
    WorkflowExecution,
    WorkflowPlan,
    WorkflowTask,
)
from app.models.quality import ResearchQAReport
from app.repositories.base import apply_exact_filters, paginate_scalars


class OrchestrationRepository:
    """Strict tenant-scoped query helpers for research runs, tasks, outputs, and traces."""

    @staticmethod
    async def list_agent_registrations(
        db: AsyncSession,
        *,
        active_only: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AgentRegistration], int]:
        stmt = select(AgentRegistration).order_by(
            AgentRegistration.agent_type.asc(), AgentRegistration.version.desc()
        )
        if active_only:
            stmt = stmt.where(AgentRegistration.is_active.is_(True))
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def get_run_by_idempotency(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        idempotency_key: str,
    ) -> ResearchRun | None:
        return await db.scalar(
            select(ResearchRun).where(
                ResearchRun.workspace_id == workspace_id,
                ResearchRun.idempotency_key == idempotency_key,
            )
        )

    @staticmethod
    async def get_run(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
    ) -> ResearchRun | None:
        return await db.scalar(
            select(ResearchRun).where(
                ResearchRun.workspace_id == workspace_id,
                ResearchRun.id == run_id,
            )
        )

    @staticmethod
    async def list_runs(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        status_filter: str | None = None,
        category_filter: str | None = None,
        qa_status: str | None = None,
        entity_id: UUID | None = None,
        created_by: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        search: str | None = None,
        include_archived: bool = False,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ResearchRun], int]:
        stmt = select(ResearchRun).where(ResearchRun.workspace_id == workspace_id)
        if not include_archived:
            stmt = stmt.where(ResearchRun.is_archived.is_(False))
        stmt = apply_exact_filters(
            stmt,
            [
                ResearchRun.status == status_filter if status_filter else None,
                ResearchRun.research_category == category_filter if category_filter else None,
                ResearchRun.created_by == created_by if created_by else None,
            ],
        )
        if entity_id is not None:
            stmt = stmt.where(
                or_(
                    ResearchRun.target_company_id == entity_id,
                    ResearchRun.target_portfolio_id == entity_id,
                )
            )
        if date_from is not None:
            stmt = stmt.where(ResearchRun.created_at >= date_from)
        if date_to is not None:
            stmt = stmt.where(ResearchRun.created_at <= date_to)
        if search:
            pat = f"%{search.strip()}%"
            stmt = stmt.where(or_(ResearchRun.query.ilike(pat), ResearchRun.title.ilike(pat)))
        if qa_status:
            qa_subq = exists(
                select(ResearchQAReport.id).where(
                    ResearchQAReport.workspace_id == ResearchRun.workspace_id,
                    ResearchQAReport.research_id == ResearchRun.id,
                    ResearchQAReport.qa_status == qa_status,
                )
            )
            stmt = stmt.where(qa_subq)
        stmt = stmt.order_by(ResearchRun.created_at.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def get_latest_plan(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
    ) -> WorkflowPlan | None:
        return await db.scalar(
            select(WorkflowPlan)
            .where(
                WorkflowPlan.workspace_id == workspace_id,
                WorkflowPlan.run_id == run_id,
            )
            .order_by(WorkflowPlan.plan_version.desc())
        )

    @staticmethod
    async def get_latest_execution(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
    ) -> WorkflowExecution | None:
        return await db.scalar(
            select(WorkflowExecution)
            .where(
                WorkflowExecution.workspace_id == workspace_id,
                WorkflowExecution.run_id == run_id,
            )
            .order_by(WorkflowExecution.created_at.desc())
        )

    @staticmethod
    async def list_tasks(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
        execution_id: UUID | None = None,
    ) -> list[WorkflowTask]:
        stmt = select(WorkflowTask).where(
            WorkflowTask.workspace_id == workspace_id,
            WorkflowTask.run_id == run_id,
        )
        if execution_id is not None:
            stmt = stmt.where(WorkflowTask.execution_id == execution_id)
        stmt = stmt.order_by(WorkflowTask.priority.asc(), WorkflowTask.task_key.asc())
        return list((await db.scalars(stmt)).all())

    @staticmethod
    async def list_dependencies(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        execution_id: UUID,
    ) -> list[WorkflowDependency]:
        return list(
            (
                await db.scalars(
                    select(WorkflowDependency).where(
                        WorkflowDependency.workspace_id == workspace_id,
                        WorkflowDependency.execution_id == execution_id,
                    )
                )
            ).all()
        )

    @staticmethod
    async def list_agent_executions_for_run(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
    ) -> list[AgentExecution]:
        return list(
            (
                await db.scalars(
                    select(AgentExecution)
                    .where(
                        AgentExecution.workspace_id == workspace_id,
                        AgentExecution.run_id == run_id,
                    )
                    .order_by(AgentExecution.created_at.asc(), AgentExecution.attempt_number.asc())
                )
            ).all()
        )

    @staticmethod
    async def list_agent_executions(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID | None = None,
        agent_type: str | None = None,
        status_filter: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[AgentExecution], int]:
        stmt = select(AgentExecution).where(AgentExecution.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                AgentExecution.run_id == run_id if run_id else None,
                AgentExecution.agent_type == agent_type if agent_type else None,
                AgentExecution.status == status_filter if status_filter else None,
            ],
        ).order_by(AgentExecution.created_at.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def get_agent_execution(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        execution_id: UUID,
    ) -> AgentExecution | None:
        return await db.scalar(
            select(AgentExecution).where(
                AgentExecution.workspace_id == workspace_id,
                AgentExecution.id == execution_id,
            )
        )

    @staticmethod
    async def list_outputs(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
    ) -> list[AgentOutputRecord]:
        return list(
            (
                await db.scalars(
                    select(AgentOutputRecord)
                    .where(
                        AgentOutputRecord.workspace_id == workspace_id,
                        AgentOutputRecord.run_id == run_id,
                    )
                    .order_by(AgentOutputRecord.created_at.asc())
                )
            ).all()
        )

    @staticmethod
    async def list_events(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[WorkflowEvent], int]:
        stmt = (
            select(WorkflowEvent)
            .where(
                WorkflowEvent.workspace_id == workspace_id,
                WorkflowEvent.run_id == run_id,
            )
            .order_by(WorkflowEvent.created_at.asc())
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def list_checkpoints(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
    ) -> list[ExecutionCheckpoint]:
        return list(
            (
                await db.scalars(
                    select(ExecutionCheckpoint)
                    .where(
                        ExecutionCheckpoint.workspace_id == workspace_id,
                        ExecutionCheckpoint.run_id == run_id,
                    )
                    .order_by(ExecutionCheckpoint.checkpoint_sequence.asc())
                )
            ).all()
        )

    @staticmethod
    async def list_llm_records(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        agent_execution_id: UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[LLMExecutionRecord], int]:
        stmt = (
            select(LLMExecutionRecord)
            .where(
                LLMExecutionRecord.workspace_id == workspace_id,
                LLMExecutionRecord.agent_execution_id == agent_execution_id,
            )
            .order_by(LLMExecutionRecord.created_at.asc())
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)
