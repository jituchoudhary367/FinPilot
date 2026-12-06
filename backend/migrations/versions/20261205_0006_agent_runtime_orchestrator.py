"""Add Phase 6 Agent Runtime & Orchestrator tables, composite FKs, seeds, grants, and RLS.

Revision ID: 0006_agent_runtime_orchestrator
Revises: 0005_financial_processing
Create Date: 2026-12-05 18:25:00
"""

import json
import re
from collections.abc import Sequence
from uuid import NAMESPACE_DNS, uuid5

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "0006_agent_runtime_orchestrator"
down_revision: str | Sequence[str] | None = "0005_financial_processing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

_WORKFLOW_STATUS_SQL = (
    "('created', 'validating', 'planning', 'queued', 'running', 'collecting_results', "
    "'validating_evidence', 'synthesizing', 'evaluating', 'review_required', 'approved', "
    "'rejected', 'completed', 'partially_completed', 'failed', 'cancelled')"
)

_AGENT_EXECUTION_STATUS_SQL = (
    "('pending', 'queued', 'running', 'succeeded', 'succeeded_with_warnings', "
    "'failed', 'retrying', 'blocked', 'skipped', 'cancelled', 'timed_out')"
)

_FAILURE_CATEGORY_SQL = (
    "('validation_error', 'authorization_error', 'tool_execution_error', "
    "'provider_unavailable', 'rate_limited', 'timeout', 'internal_error', "
    "'dependency_failed', 'resource_limit_exceeded', 'cancelled')"
)

_WORKSPACE_ORCHESTRATION_TABLES: tuple[str, ...] = (
    "research_runs",
    "workflow_plans",
    "workflow_executions",
    "workflow_tasks",
    "workflow_dependencies",
    "agent_executions",
    "agent_outputs",
    "workflow_events",
    "execution_checkpoints",
    "llm_execution_records",
)

_APPEND_ONLY_TABLES: tuple[str, ...] = (
    "workflow_events",
    "execution_checkpoints",
    "llm_execution_records",
)

_MUTABLE_WORKSPACE_TABLES: tuple[str, ...] = (
    "research_runs",
    "workflow_plans",
    "workflow_executions",
    "workflow_tasks",
    "workflow_dependencies",
    "agent_executions",
    "agent_outputs",
)

_BASELINE_AGENT_SEEDS: tuple[dict[str, object], ...] = (
    {
        "agent_name": "Market Research Agent",
        "agent_type": "market_research",
        "version": "1.0.0",
        "description": "Collects and structures company, industry, and market context.",
        "capabilities": ["market_research", "company_overview", "market_data_lookup"],
        "allowed_tool_names": [
            "fetch_market_quote",
            "fetch_company_profile",
            "fetch_price_history",
        ],
        "is_restricted_external_tools": False,
        "default_timeout_seconds": 30.0,
        "max_retries": 2,
    },
    {
        "agent_name": "Financial Statement Agent",
        "agent_type": "financial_statement",
        "version": "1.0.0",
        "description": "Analyzes verified financial statements, metrics, and calculation lineage.",
        "capabilities": ["financial_statements", "ratios", "cash_flow_review"],
        "allowed_tool_names": ["fetch_financial_statements", "fetch_company_filings"],
        "is_restricted_external_tools": False,
        "default_timeout_seconds": 30.0,
        "max_retries": 2,
    },
    {
        "agent_name": "Risk Analysis Agent",
        "agent_type": "risk_analysis",
        "version": "1.0.0",
        "description": "Evaluates company, market, balance-sheet, and concentration risk factors.",
        "capabilities": ["risk_assessment", "volatility_review", "credit_flags"],
        "allowed_tool_names": ["fetch_market_quote", "fetch_financial_statements"],
        "is_restricted_external_tools": False,
        "default_timeout_seconds": 30.0,
        "max_retries": 2,
    },
    {
        "agent_name": "Portfolio Analysis Agent",
        "agent_type": "portfolio_analysis",
        "version": "1.0.0",
        "description": "Evaluates portfolio holdings, weights, exposures, and diversification.",
        "capabilities": ["portfolio_allocation", "exposure_analysis", "holdings_review"],
        "allowed_tool_names": ["fetch_market_quote"],
        "is_restricted_external_tools": False,
        "default_timeout_seconds": 30.0,
        "max_retries": 2,
    },
    {
        "agent_name": "Economic Research Agent",
        "agent_type": "economic_research",
        "version": "1.0.0",
        "description": "Evaluates macroeconomic indicators, rates, inflation, and cycle regimes.",
        "capabilities": ["macro_research", "rates_and_inflation", "regime_context"],
        "allowed_tool_names": ["fetch_economic_indicator"],
        "is_restricted_external_tools": False,
        "default_timeout_seconds": 30.0,
        "max_retries": 2,
    },
    {
        "agent_name": "Investment Committee Agent",
        "agent_type": "investment_committee",
        "version": "1.0.0",
        "description": (
            "Synthesizes validated upstream agent findings without direct external MCP tool calls."
        ),
        "capabilities": ["cross_agent_synthesis", "decision_memo_drafting"],
        "allowed_tool_names": [],
        "is_restricted_external_tools": True,
        "default_timeout_seconds": 45.0,
        "max_retries": 1,
    },
)


def _validated_role_name(name: str) -> str:
    if not _ROLE_NAME_RE.match(name):
        raise ValueError(f"Unsafe PostgreSQL role identifier: {name!r}")
    return name


def upgrade() -> None:
    """Create Phase 6 agent runtime & orchestrator schema, seed agents, grants, and RLS."""
    op.create_table(
        "agent_registrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(length=120), nullable=False),
        sa.Column("agent_type", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "capabilities",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "allowed_tool_names",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "required_input_schema",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "output_schema",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "default_timeout_seconds",
            sa.Float(),
            server_default=sa.text("30.0"),
            nullable=False,
        ),
        sa.Column("max_retries", sa.Integer(), server_default=sa.text("2"), nullable=False),
        sa.Column(
            "is_restricted_external_tools",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "default_timeout_seconds > 0", name="ck_agent_registrations_positive_timeout"
        ),
        sa.CheckConstraint("max_retries >= 0", name="ck_agent_registrations_non_negative_retries"),
        sa.PrimaryKeyConstraint("id", name="pk_agent_registrations"),
        sa.UniqueConstraint("agent_type", "version", name="uq_agent_registrations_type_version"),
        sa.UniqueConstraint("agent_name", "version", name="uq_agent_registrations_name_version"),
    )
    op.create_index(
        op.f("ix_agent_registrations_agent_name"), "agent_registrations", ["agent_name"]
    )
    op.create_index(
        op.f("ix_agent_registrations_agent_type"), "agent_registrations", ["agent_type"]
    )

    op.create_table(
        "research_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("research_category", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'created'"),
            nullable=False,
        ),
        sa.Column("target_company_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_portfolio_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("context_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "research_context",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "execution_budget",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_category", sa.String(length=48), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"status IN {_WORKFLOW_STATUS_SQL}", name="ck_research_runs_valid_status"
        ),
        sa.CheckConstraint(
            f"error_category IS NULL OR error_category IN {_FAILURE_CATEGORY_SQL}",
            name="ck_research_runs_valid_error_category",
        ),
        sa.CheckConstraint(
            "context_version >= 1", name="ck_research_runs_positive_context_version"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_research_runs_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_research_runs_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by"],
            ["users.id"],
            name="fk_research_runs_cancelled_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "target_company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_research_runs_ws_company",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "target_portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            name="fk_research_runs_ws_portfolio",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_research_runs"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_research_runs_ws_id"),
        sa.UniqueConstraint(
            "workspace_id", "idempotency_key", name="uq_research_runs_ws_idempotency"
        ),
    )
    op.create_index(op.f("ix_research_runs_created_by"), "research_runs", ["created_by"])
    op.create_index(
        op.f("ix_research_runs_research_category"), "research_runs", ["research_category"]
    )
    op.create_index(op.f("ix_research_runs_status"), "research_runs", ["status"])
    op.create_index(
        op.f("ix_research_runs_target_company_id"), "research_runs", ["target_company_id"]
    )
    op.create_index(
        op.f("ix_research_runs_target_portfolio_id"), "research_runs", ["target_portfolio_id"]
    )
    op.create_index(op.f("ix_research_runs_workspace_id"), "research_runs", ["workspace_id"])

    op.create_table(
        "workflow_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("research_category", sa.String(length=64), nullable=False),
        sa.Column(
            "planner_mode",
            sa.String(length=40),
            server_default=sa.text("'deterministic'"),
            nullable=False,
        ),
        sa.Column(
            "selected_agents",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "skipped_agents",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "selection_rationale",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "dag_definition",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "validation_status",
            sa.String(length=24),
            server_default=sa.text("'valid'"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("plan_version >= 1", name="ck_workflow_plans_positive_plan_version"),
        sa.CheckConstraint(
            "validation_status IN ('valid', 'rejected')", name="ck_workflow_plans_valid_status"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_workflow_plans_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_workflow_plans_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_workflow_plans_ws_run",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_plans"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_workflow_plans_ws_id"),
        sa.UniqueConstraint(
            "workspace_id", "run_id", "plan_version", name="uq_workflow_plans_run_ver"
        ),
    )
    op.create_index(op.f("ix_workflow_plans_run_id"), "workflow_plans", ["run_id"])
    op.create_index(op.f("ix_workflow_plans_workspace_id"), "workflow_plans", ["workspace_id"])

    op.create_table(
        "workflow_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'created'"),
            nullable=False,
        ),
        sa.Column(
            "scheduler_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("max_concurrency", sa.Integer(), server_default=sa.text("4"), nullable=False),
        sa.Column("active_step_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_steps", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("completed_steps", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("failed_steps", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("skipped_steps", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_prompt_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "total_completion_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "total_cost_usd",
            sa.Numeric(precision=12, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("correlation_id", sa.String(length=120), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"status IN {_WORKFLOW_STATUS_SQL}", name="ck_workflow_executions_valid_status"
        ),
        sa.CheckConstraint(
            "max_concurrency >= 1", name="ck_workflow_executions_positive_max_concurrency"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_workflow_executions_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_workflow_executions_ws_run",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "plan_id"],
            ["workflow_plans.workspace_id", "workflow_plans.id"],
            name="fk_workflow_executions_ws_plan",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_executions"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_workflow_executions_ws_id"),
    )
    op.create_index(
        op.f("ix_workflow_executions_correlation_id"), "workflow_executions", ["correlation_id"]
    )
    op.create_index(op.f("ix_workflow_executions_plan_id"), "workflow_executions", ["plan_id"])
    op.create_index(op.f("ix_workflow_executions_run_id"), "workflow_executions", ["run_id"])
    op.create_index(op.f("ix_workflow_executions_status"), "workflow_executions", ["status"])
    op.create_index(
        op.f("ix_workflow_executions_workspace_id"), "workflow_executions", ["workspace_id"]
    )

    op.create_table(
        "workflow_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_key", sa.String(length=120), nullable=False),
        sa.Column("agent_registration_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_type", sa.String(length=64), nullable=False),
        sa.Column("agent_version", sa.String(length=32), nullable=False),
        sa.Column(
            "status", sa.String(length=32), server_default=sa.text("'pending'"), nullable=False
        ),
        sa.Column("is_optional", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_retries", sa.Integer(), server_default=sa.text("2"), nullable=False),
        sa.Column("timeout_seconds", sa.Float(), server_default=sa.text("30.0"), nullable=False),
        sa.Column("priority", sa.Integer(), server_default=sa.text("100"), nullable=False),
        sa.Column(
            "task_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("celery_task_id", sa.String(length=120), nullable=True),
        sa.Column("last_error_category", sa.String(length=48), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"status IN {_AGENT_EXECUTION_STATUS_SQL}", name="ck_workflow_tasks_valid_status"
        ),
        sa.CheckConstraint(
            f"last_error_category IS NULL OR last_error_category IN {_FAILURE_CATEGORY_SQL}",
            name="ck_workflow_tasks_valid_last_error_category",
        ),
        sa.CheckConstraint("timeout_seconds > 0", name="ck_workflow_tasks_positive_timeout"),
        sa.CheckConstraint("max_retries >= 0", name="ck_workflow_tasks_non_negative_retries"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_workflow_tasks_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["agent_registration_id"],
            ["agent_registrations.id"],
            name="fk_workflow_tasks_agent_reg",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_workflow_tasks_ws_exec",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_workflow_tasks_ws_run",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_tasks"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_workflow_tasks_ws_id"),
        sa.UniqueConstraint(
            "workspace_id", "execution_id", "task_key", name="uq_workflow_tasks_ws_exec_key"
        ),
    )
    op.create_index(
        op.f("ix_workflow_tasks_agent_registration_id"), "workflow_tasks", ["agent_registration_id"]
    )
    op.create_index(op.f("ix_workflow_tasks_agent_type"), "workflow_tasks", ["agent_type"])
    op.create_index(op.f("ix_workflow_tasks_execution_id"), "workflow_tasks", ["execution_id"])
    op.create_index(op.f("ix_workflow_tasks_run_id"), "workflow_tasks", ["run_id"])
    op.create_index(op.f("ix_workflow_tasks_status"), "workflow_tasks", ["status"])
    op.create_index(op.f("ix_workflow_tasks_workspace_id"), "workflow_tasks", ["workspace_id"])

    op.create_table(
        "workflow_dependencies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("upstream_task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("downstream_task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "dependency_type",
            sa.String(length=24),
            server_default=sa.text("'required'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "upstream_task_id <> downstream_task_id",
            name="ck_workflow_dependencies_no_self_dependency",
        ),
        sa.CheckConstraint(
            "dependency_type IN ('required', 'optional')",
            name="ck_workflow_dependencies_valid_dependency_type",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_workflow_dependencies_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_workflow_dependencies_ws_exec",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "upstream_task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_workflow_dependencies_ws_upstream",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "downstream_task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_workflow_dependencies_ws_downstream",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_dependencies"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_workflow_dependencies_ws_id"),
        sa.UniqueConstraint(
            "workspace_id",
            "upstream_task_id",
            "downstream_task_id",
            name="uq_workflow_dependencies_edge",
        ),
    )
    op.create_index(
        op.f("ix_workflow_dependencies_downstream_task_id"),
        "workflow_dependencies",
        ["downstream_task_id"],
    )
    op.create_index(
        op.f("ix_workflow_dependencies_execution_id"), "workflow_dependencies", ["execution_id"]
    )
    op.create_index(
        op.f("ix_workflow_dependencies_upstream_task_id"),
        "workflow_dependencies",
        ["upstream_task_id"],
    )
    op.create_index(
        op.f("ix_workflow_dependencies_workspace_id"), "workflow_dependencies", ["workspace_id"]
    )

    op.create_table(
        "agent_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_registration_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_type", sa.String(length=64), nullable=False),
        sa.Column("agent_version", sa.String(length=32), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column(
            "status", sa.String(length=32), server_default=sa.text("'queued'"), nullable=False
        ),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column(
            "input_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "execution_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("failure_category", sa.String(length=48), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_scheduled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("celery_task_id", sa.String(length=120), nullable=True),
        sa.Column("worker_id", sa.String(length=120), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"status IN {_AGENT_EXECUTION_STATUS_SQL}", name="ck_agent_executions_valid_status"
        ),
        sa.CheckConstraint("attempt_number >= 1", name="ck_agent_executions_positive_attempt"),
        sa.CheckConstraint(
            f"failure_category IS NULL OR failure_category IN {_FAILURE_CATEGORY_SQL}",
            name="ck_agent_executions_valid_failure_category",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_agent_executions_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["agent_registration_id"],
            ["agent_registrations.id"],
            name="fk_agent_executions_agent_reg",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_agent_executions_ws_run",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_agent_executions_ws_exec",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_agent_executions_ws_task",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_agent_executions"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_agent_executions_ws_id"),
        sa.UniqueConstraint(
            "workspace_id", "task_id", "attempt_number", name="uq_agent_executions_ws_task_attempt"
        ),
        sa.UniqueConstraint(
            "workspace_id", "idempotency_key", name="uq_agent_executions_ws_idempotency"
        ),
    )
    op.create_index(op.f("ix_agent_executions_agent_type"), "agent_executions", ["agent_type"])
    op.create_index(op.f("ix_agent_executions_execution_id"), "agent_executions", ["execution_id"])
    op.create_index(op.f("ix_agent_executions_run_id"), "agent_executions", ["run_id"])
    op.create_index(op.f("ix_agent_executions_status"), "agent_executions", ["status"])
    op.create_index(op.f("ix_agent_executions_task_id"), "agent_executions", ["task_id"])
    op.create_index(op.f("ix_agent_executions_workspace_id"), "agent_executions", ["workspace_id"])

    op.create_table(
        "agent_outputs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_type", sa.String(length=64), nullable=False),
        sa.Column("agent_version", sa.String(length=32), nullable=False),
        sa.Column(
            "output_schema_version",
            sa.String(length=32),
            server_default=sa.text("'1.0.0'"),
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "findings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "assumptions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "limitations",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "unresolved_questions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "evidence_refs",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "calculation_refs",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("confidence_rationale", sa.Text(), nullable=False),
        sa.Column(
            "validation_status",
            sa.String(length=32),
            server_default=sa.text("'validated'"),
            nullable=False,
        ),
        sa.Column(
            "validation_warnings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "validation_errors",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "raw_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "confidence_score >= 0.0 AND confidence_score <= 1.0",
            name="ck_agent_outputs_valid_confidence_score",
        ),
        sa.CheckConstraint(
            "validation_status IN ('validated', 'validated_with_warnings', 'rejected')",
            name="ck_agent_outputs_valid_validation_status",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_agent_outputs_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_agent_outputs_ws_run",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_agent_outputs_ws_exec",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_agent_outputs_ws_task",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "agent_execution_id"],
            ["agent_executions.workspace_id", "agent_executions.id"],
            name="fk_agent_outputs_ws_agent_exec",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_agent_outputs"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_agent_outputs_ws_id"),
        sa.UniqueConstraint(
            "workspace_id", "agent_execution_id", name="uq_agent_outputs_ws_agent_exec"
        ),
    )
    op.create_index(
        op.f("ix_agent_outputs_agent_execution_id"), "agent_outputs", ["agent_execution_id"]
    )
    op.create_index(op.f("ix_agent_outputs_agent_type"), "agent_outputs", ["agent_type"])
    op.create_index(op.f("ix_agent_outputs_execution_id"), "agent_outputs", ["execution_id"])
    op.create_index(op.f("ix_agent_outputs_run_id"), "agent_outputs", ["run_id"])
    op.create_index(op.f("ix_agent_outputs_task_id"), "agent_outputs", ["task_id"])
    op.create_index(op.f("ix_agent_outputs_workspace_id"), "agent_outputs", ["workspace_id"])

    op.create_table(
        "workflow_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("from_state", sa.String(length=48), nullable=True),
        sa.Column("to_state", sa.String(length=48), nullable=True),
        sa.Column(
            "actor_type", sa.String(length=32), server_default=sa.text("'system'"), nullable=False
        ),
        sa.Column("actor_id", sa.String(length=120), nullable=True),
        sa.Column("correlation_id", sa.String(length=120), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_workflow_events_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_workflow_events_ws_run",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_workflow_events_ws_exec",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "task_id"],
            ["workflow_tasks.workspace_id", "workflow_tasks.id"],
            name="fk_workflow_events_ws_task",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "agent_execution_id"],
            ["agent_executions.workspace_id", "agent_executions.id"],
            name="fk_workflow_events_ws_agent_exec",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_events"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_workflow_events_ws_id"),
    )
    op.create_index(
        op.f("ix_workflow_events_agent_execution_id"), "workflow_events", ["agent_execution_id"]
    )
    op.create_index(
        op.f("ix_workflow_events_correlation_id"), "workflow_events", ["correlation_id"]
    )
    op.create_index(op.f("ix_workflow_events_event_type"), "workflow_events", ["event_type"])
    op.create_index(op.f("ix_workflow_events_execution_id"), "workflow_events", ["execution_id"])
    op.create_index(op.f("ix_workflow_events_run_id"), "workflow_events", ["run_id"])
    op.create_index(op.f("ix_workflow_events_task_id"), "workflow_events", ["task_id"])
    op.create_index(op.f("ix_workflow_events_workspace_id"), "workflow_events", ["workspace_id"])

    op.create_table(
        "execution_checkpoints",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("checkpoint_sequence", sa.Integer(), nullable=False),
        sa.Column("workflow_status", sa.String(length=32), nullable=False),
        sa.Column(
            "completed_task_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "failed_task_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "skipped_task_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "pending_task_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "state_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "checkpoint_sequence >= 1", name="ck_execution_checkpoints_positive_sequence"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_execution_checkpoints_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_execution_checkpoints_ws_run",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_execution_checkpoints_ws_exec",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_execution_checkpoints"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_execution_checkpoints_ws_id"),
        sa.UniqueConstraint(
            "workspace_id",
            "execution_id",
            "checkpoint_sequence",
            name="uq_execution_checkpoints_ws_exec_seq",
        ),
    )
    op.create_index(
        op.f("ix_execution_checkpoints_execution_id"), "execution_checkpoints", ["execution_id"]
    )
    op.create_index(op.f("ix_execution_checkpoints_run_id"), "execution_checkpoints", ["run_id"])
    op.create_index(
        op.f("ix_execution_checkpoints_workspace_id"), "execution_checkpoints", ["workspace_id"]
    )

    op.create_table(
        "llm_execution_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("provider", sa.String(length=48), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column(
            "prompt_template_version",
            sa.String(length=32),
            server_default=sa.text("'1.0.0'"),
            nullable=False,
        ),
        sa.Column("fallback_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("fallback_from_provider", sa.String(length=48), nullable=True),
        sa.Column("fallback_from_model", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "estimated_cost_usd",
            sa.Numeric(precision=12, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("latency_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "request_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('succeeded', 'failed', 'timeout', 'rate_limited', 'validation_failed')",
            name="ck_llm_execution_records_valid_status",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_llm_execution_records_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_llm_execution_records_ws_run",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "agent_execution_id"],
            ["agent_executions.workspace_id", "agent_executions.id"],
            name="fk_llm_execution_records_ws_agent_exec",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_llm_execution_records"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_llm_execution_records_ws_id"),
    )
    op.create_index(
        op.f("ix_llm_execution_records_agent_execution_id"),
        "llm_execution_records",
        ["agent_execution_id"],
    )
    op.create_index(
        op.f("ix_llm_execution_records_provider"), "llm_execution_records", ["provider"]
    )
    op.create_index(op.f("ix_llm_execution_records_run_id"), "llm_execution_records", ["run_id"])
    op.create_index(op.f("ix_llm_execution_records_status"), "llm_execution_records", ["status"])
    op.create_index(
        op.f("ix_llm_execution_records_workspace_id"), "llm_execution_records", ["workspace_id"]
    )

    # Seed the six canonical specialized agent registrations cleanly with deterministic UUIDs.
    agent_reg_table = sa.table(
        "agent_registrations",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("agent_name", sa.String()),
        sa.column("agent_type", sa.String()),
        sa.column("version", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("capabilities", postgresql.JSONB()),
        sa.column("allowed_tool_names", postgresql.JSONB()),
        sa.column("required_input_schema", postgresql.JSONB()),
        sa.column("output_schema", postgresql.JSONB()),
        sa.column("default_timeout_seconds", sa.Float()),
        sa.column("max_retries", sa.Integer()),
        sa.column("is_restricted_external_tools", sa.Boolean()),
        sa.column("is_active", sa.Boolean()),
    )
    rows = []
    for seed in _BASELINE_AGENT_SEEDS:
        seed_id = uuid5(NAMESPACE_DNS, f"finpilot.agent.{seed['agent_type']}.{seed['version']}")
        rows.append(
            {
                "id": seed_id,
                "agent_name": seed["agent_name"],
                "agent_type": seed["agent_type"],
                "version": seed["version"],
                "description": seed["description"],
                "capabilities": json.loads(json.dumps(seed["capabilities"])),
                "allowed_tool_names": json.loads(json.dumps(seed["allowed_tool_names"])),
                "required_input_schema": {"type": "AgentInput", "version": "1.0.0"},
                "output_schema": {"type": "AgentOutput", "version": "1.0.0"},
                "default_timeout_seconds": seed["default_timeout_seconds"],
                "max_retries": seed["max_retries"],
                "is_restricted_external_tools": seed["is_restricted_external_tools"],
                "is_active": True,
            }
        )
    op.bulk_insert(agent_reg_table, rows)

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON agent_registrations TO {app_role};")
    append_tables = ", ".join(_APPEND_ONLY_TABLES)
    mutable_tables = ", ".join(_MUTABLE_WORKSPACE_TABLES)
    op.execute(f"GRANT SELECT, INSERT ON {append_tables} TO {app_role};")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {mutable_tables} TO {app_role};")

    ws_predicate = (
        "NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL "
        "AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid"
    )
    for table in _WORKSPACE_ORCHESTRATION_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT "
            f"WITH CHECK ({ws_predicate});"
        )
        if table in _MUTABLE_WORKSPACE_TABLES:
            op.execute(
                f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE "
                f"USING ({ws_predicate}) WITH CHECK ({ws_predicate});"
            )
            op.execute(
                f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING ({ws_predicate});"
            )


def downgrade() -> None:
    """Drop Phase 6 RLS policies, grants, and orchestration tables."""
    for table in _WORKSPACE_ORCHESTRATION_TABLES:
        ops = (
            ("delete", "update", "insert", "select")
            if table in _MUTABLE_WORKSPACE_TABLES
            else ("insert", "select")
        )
        for op_name in ops:
            op.execute(f"DROP POLICY IF EXISTS {table}_{op_name}_policy ON {table};")

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    all_tables = ", ".join(("agent_registrations", *_WORKSPACE_ORCHESTRATION_TABLES))
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{app_role}') THEN
                REVOKE ALL PRIVILEGES ON {all_tables} FROM {app_role};
            END IF;
        END
        $$;
        """  # noqa: S608
    )

    op.drop_table("llm_execution_records")
    op.drop_table("execution_checkpoints")
    op.drop_table("workflow_events")
    op.drop_table("agent_outputs")
    op.drop_table("agent_executions")
    op.drop_table("workflow_dependencies")
    op.drop_table("workflow_tasks")
    op.drop_table("workflow_executions")
    op.drop_table("workflow_plans")
    op.drop_table("research_runs")
    op.drop_table("agent_registrations")
