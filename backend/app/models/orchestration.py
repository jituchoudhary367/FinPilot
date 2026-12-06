"""Phase 6 ORM models for agent registry, workflow orchestration, execution, and LLM tracing."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

WORKFLOW_STATUS_SQL = (
    "('created', 'validating', 'planning', 'queued', 'running', 'collecting_results', "
    "'validating_evidence', 'synthesizing', 'evaluating', 'review_required', 'approved', "
    "'rejected', 'completed', 'partially_completed', 'failed', 'cancelled')"
)

AGENT_EXECUTION_STATUS_SQL = (
    "('pending', 'queued', 'running', 'succeeded', 'succeeded_with_warnings', "
    "'failed', 'retrying', 'blocked', 'skipped', 'cancelled', 'timed_out')"
)

FAILURE_CATEGORY_SQL = (
    "('validation_error', 'authorization_error', 'tool_execution_error', "
    "'provider_unavailable', 'rate_limited', 'timeout', 'internal_error', "
    "'dependency_failed', 'resource_limit_exceeded', 'cancelled')"
)


class AgentRegistration(Base):
    """Registered platform agent definition with capabilities, schemas, and version metadata."""

    __tablename__ = "agent_registrations"
    __table_args__ = (
        UniqueConstraint("agent_type", "version", name="uq_agent_registrations_type_version"),
        UniqueConstraint("agent_name", "version", name="uq_agent_registrations_name_version"),
        CheckConstraint("default_timeout_seconds > 0", name="positive_timeout"),
        CheckConstraint("max_retries >= 0", name="non_negative_retries"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    agent_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    agent_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    capabilities: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    allowed_tool_names: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    required_input_schema: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    output_schema: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    default_timeout_seconds: Mapped[float] = mapped_column(
        Float, nullable=False, default=30.0, server_default=text("30.0")
    )
    max_retries: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default=text("2")
    )
    is_restricted_external_tools: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=lambda: datetime.now(tz=UTC),
    )


class ResearchRun(Base):
    """Top-level workspace-scoped research workflow run initiated by a user."""

    __tablename__ = "research_runs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_research_runs_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "idempotency_key",
            name="uq_research_runs_ws_idempotency",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "target_company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_research_runs_ws_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "target_portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            name="fk_research_runs_ws_portfolio",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "parent_run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_research_runs_ws_parent",
            ondelete="SET NULL",
        ),
        CheckConstraint(f"status IN {WORKFLOW_STATUS_SQL}", name="valid_status"),
        CheckConstraint(
            f"error_category IS NULL OR error_category IN {FAILURE_CATEGORY_SQL}",
            name="valid_error_category",
        ),
        CheckConstraint("context_version >= 1", name="positive_context_version"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_archived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false"), index=True
    )
    parent_run_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    query: Mapped[str] = mapped_column(Text, nullable=False)
    research_category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default="created",
        server_default=text("'created'"),
    )
    target_company_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    target_portfolio_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    context_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    research_context: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    execution_budget: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    error_category: Mapped[str | None] = mapped_column(String(48), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=lambda: datetime.now(tz=UTC),
    )


class WorkflowPlan(Base):
    """Validated workflow routing plan with agent selection rationale and DAG definition."""

    __tablename__ = "workflow_plans"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_workflow_plans_ws_id"),
        UniqueConstraint(
            "workspace_id", "run_id", "plan_version", name="uq_workflow_plans_run_ver"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_workflow_plans_ws_run",
            ondelete="CASCADE",
        ),
        CheckConstraint("plan_version >= 1", name="positive_plan_version"),
        CheckConstraint("validation_status IN ('valid', 'rejected')", name="valid_status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    plan_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    research_category: Mapped[str] = mapped_column(String(64), nullable=False)
    planner_mode: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="deterministic",
        server_default=text("'deterministic'"),
    )
    selected_agents: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    skipped_agents: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    selection_rationale: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    dag_definition: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    validation_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="valid",
        server_default=text("'valid'"),
    )
    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )


class WorkflowExecution(Base):
    """Durable workflow execution state tracking DAG progress, budgets, and usage totals."""

    __tablename__ = "workflow_executions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_workflow_executions_ws_id"),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_workflow_executions_ws_run",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "plan_id"],
            ["workflow_plans.workspace_id", "workflow_plans.id"],
            name="fk_workflow_executions_ws_plan",
            ondelete="RESTRICT",
        ),
        CheckConstraint(f"status IN {WORKFLOW_STATUS_SQL}", name="valid_status"),
        CheckConstraint("max_concurrency >= 1", name="positive_max_concurrency"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    plan_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default="created",
        server_default=text("'created'"),
    )
    scheduler_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    max_concurrency: Mapped[int] = mapped_column(
        Integer, nullable=False, default=4, server_default=text("4")
    )
    active_step_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    total_steps: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    completed_steps: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    failed_steps: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    skipped_steps: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    total_prompt_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    total_completion_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    total_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6),
        nullable=False,
        default=Decimal("0.000000"),
        server_default=text("0"),
    )
    correlation_id: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=lambda: datetime.now(tz=UTC),
    )


class WorkflowTask(Base):
    """Scheduled DAG node representing a single planned agent unit of work."""

    __tablename__ = "workflow_tasks"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_workflow_tasks_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "execution_id",
            "task_key",
            name="uq_workflow_tasks_ws_exec_key",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_workflow_tasks_ws_exec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_workflow_tasks_ws_run",
            ondelete="CASCADE",
        ),
        CheckConstraint(f"status IN {AGENT_EXECUTION_STATUS_SQL}", name="valid_status"),
        CheckConstraint(
            f"last_error_category IS NULL OR last_error_category IN {FAILURE_CATEGORY_SQL}",
            name="valid_last_error_category",
        ),
        CheckConstraint("timeout_seconds > 0", name="positive_timeout"),
        CheckConstraint("max_retries >= 0", name="non_negative_retries"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    execution_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    task_key: Mapped[str] = mapped_column(String(120), nullable=False)
    agent_registration_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_registrations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    agent_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    agent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    is_optional: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    max_retries: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default=text("2")
    )
    timeout_seconds: Mapped[float] = mapped_column(
        Float, nullable=False, default=30.0, server_default=text("30.0")
    )
    priority: Mapped[int] = mapped_column(
        Integer, nullable=False, default=100, server_default=text("100")
    )
    task_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_error_category: Mapped[str | None] = mapped_column(String(48), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=lambda: datetime.now(tz=UTC),
    )


class WorkflowDependency(Base):
    """Directed DAG dependency edge between workflow tasks inside the same execution."""

    __tablename__ = "workflow_dependencies"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_workflow_dependencies_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "upstream_task_id",
            "downstream_task_id",
            name="uq_workflow_dependencies_edge",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_workflow_dependencies_ws_exec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "upstream_task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_workflow_dependencies_ws_upstream",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "downstream_task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_workflow_dependencies_ws_downstream",
            ondelete="CASCADE",
        ),
        CheckConstraint("upstream_task_id <> downstream_task_id", name="no_self_dependency"),
        CheckConstraint(
            "dependency_type IN ('required', 'optional')", name="valid_dependency_type"
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    execution_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    upstream_task_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=False
    )
    downstream_task_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="required",
        server_default=text("'required'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )


class AgentExecution(Base):
    """Per-attempt execution trace for a single agent task."""

    __tablename__ = "agent_executions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_agent_executions_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "task_id",
            "attempt_number",
            name="uq_agent_executions_ws_task_attempt",
        ),
        UniqueConstraint(
            "workspace_id",
            "idempotency_key",
            name="uq_agent_executions_ws_idempotency",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_agent_executions_ws_run",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_agent_executions_ws_exec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_agent_executions_ws_task",
            ondelete="CASCADE",
        ),
        CheckConstraint(f"status IN {AGENT_EXECUTION_STATUS_SQL}", name="valid_status"),
        CheckConstraint("attempt_number >= 1", name="positive_attempt"),
        CheckConstraint(
            f"failure_category IS NULL OR failure_category IN {FAILURE_CATEGORY_SQL}",
            name="valid_failure_category",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    execution_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    task_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    agent_registration_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_registrations.id", ondelete="RESTRICT"),
        nullable=True,
    )
    agent_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    agent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default="queued",
        server_default=text("'queued'"),
    )
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    input_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    execution_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    failure_category: Mapped[str | None] = mapped_column(String(48), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_scheduled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=lambda: datetime.now(tz=UTC),
    )


class AgentOutputRecord(Base):
    """Structured, validated output persisted from an agent execution attempt."""

    __tablename__ = "agent_outputs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_agent_outputs_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "agent_execution_id",
            name="uq_agent_outputs_ws_agent_exec",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_agent_outputs_ws_run",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_agent_outputs_ws_exec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_agent_outputs_ws_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "agent_execution_id"],
            ["agent_executions.workspace_id", "agent_executions.id"],
            name="fk_agent_outputs_ws_agent_exec",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "confidence_score >= 0.0 AND confidence_score <= 1.0",
            name="valid_confidence_score",
        ),
        CheckConstraint(
            "validation_status IN ('validated', 'validated_with_warnings', 'rejected')",
            name="valid_validation_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    execution_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    task_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    agent_execution_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=False
    )
    agent_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    agent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    output_schema_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="1.0.0", server_default=text("'1.0.0'")
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    findings: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    assumptions: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    limitations: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    unresolved_questions: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    evidence_refs: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    calculation_refs: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    validation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="validated",
        server_default=text("'validated'"),
    )
    validation_warnings: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    validation_errors: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    raw_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )


class WorkflowEvent(Base):
    """Append-only state transition and orchestration audit event stream."""

    __tablename__ = "workflow_events"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_workflow_events_ws_id"),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_workflow_events_ws_run",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_workflow_events_ws_exec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_workflow_events_ws_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "agent_execution_id"],
            ["agent_executions.workspace_id", "agent_executions.id"],
            name="fk_workflow_events_ws_agent_exec",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    execution_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    task_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=True)
    agent_execution_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    from_state: Mapped[str | None] = mapped_column(String(48), nullable=True)
    to_state: Mapped[str | None] = mapped_column(String(48), nullable=True)
    actor_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="system", server_default=text("'system'")
    )
    actor_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    correlation_id: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )


class ExecutionCheckpoint(Base):
    """Durable workflow execution checkpoint for worker restart recovery and resumability."""

    __tablename__ = "execution_checkpoints"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_execution_checkpoints_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "execution_id",
            "checkpoint_sequence",
            name="uq_execution_checkpoints_ws_exec_seq",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_execution_checkpoints_ws_run",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_execution_checkpoints_ws_exec",
            ondelete="CASCADE",
        ),
        CheckConstraint("checkpoint_sequence >= 1", name="positive_sequence"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    execution_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    checkpoint_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    workflow_status: Mapped[str] = mapped_column(String(32), nullable=False)
    completed_task_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    failed_task_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    skipped_task_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    pending_task_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    state_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )


class LLMExecutionRecord(Base):
    """Auditable provider-independent LLM invocation record for cost, tokens, and model lineage."""

    __tablename__ = "llm_execution_records"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_llm_execution_records_ws_id"),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_llm_execution_records_ws_run",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "agent_execution_id"],
            ["agent_executions.workspace_id", "agent_executions.id"],
            name="fk_llm_execution_records_ws_agent_exec",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "status IN ('succeeded', 'failed', 'timeout', 'rate_limited', 'validation_failed')",
            name="valid_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=True)
    agent_execution_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    provider: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_template_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="1.0.0", server_default=text("'1.0.0'")
    )
    fallback_used: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    fallback_from_provider: Mapped[str | None] = mapped_column(String(48), nullable=True)
    fallback_from_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    completion_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    total_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    estimated_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6),
        nullable=False,
        default=Decimal("0.000000"),
        server_default=text("0"),
    )
    latency_ms: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    request_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
