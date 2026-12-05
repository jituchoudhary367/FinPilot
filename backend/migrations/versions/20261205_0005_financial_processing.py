"""Add Phase 5 Financial Data Processing Engine tables, composite FKs, grants, and RLS.

Revision ID: 0005_financial_processing
Revises: 0004_mcp_gateway
Create Date: 2026-12-05 17:30:00
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "0005_financial_processing"
down_revision: str | Sequence[str] | None = "0004_mcp_gateway"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

_PROCESSING_WORKSPACE_TABLES: tuple[str, ...] = (
    "raw_data_records",
    "data_processing_runs",
    "data_processing_stages",
    "validation_results",
    "reconciliation_records",
    "calculation_records",
    "data_lineage_links",
)

_MUTABLE_PROCESSING_TABLES: tuple[str, ...] = (
    "data_processing_runs",
    "data_processing_stages",
    "validation_results",
    "reconciliation_records",
    "calculation_records",
    "data_lineage_links",
)


def _validated_role_name(name: str) -> str:
    if not _ROLE_NAME_RE.match(name):
        raise ValueError(f"Unsafe PostgreSQL role identifier: {name!r}")
    return name


def upgrade() -> None:
    """Create Phase 5 processing tables, composite foreign keys, grants, and RLS policies."""
    op.create_table(
        "raw_data_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("mcp_server_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("mcp_tool_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("gateway_execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("provider_code", sa.String(length=64), nullable=False),
        sa.Column("tool_name", sa.String(length=160), nullable=False),
        sa.Column("domain", sa.String(length=40), nullable=False),
        sa.Column(
            "content_type",
            sa.String(length=64),
            server_default=sa.text("'application/json'"),
            nullable=False,
        ),
        sa.Column("content_hash", sa.String(length=128), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "original_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("retrieval_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("supersedes_raw_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "processing_status",
            sa.String(length=32),
            server_default=sa.text("'stored'"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("version >= 1", name="ck_raw_data_records_positive_version"),
        sa.CheckConstraint(
            "domain IN ('sec_financials', 'financial_statements', 'market_data', 'economic_data')",
            name="ck_raw_data_records_valid_domain",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["gateway_execution_id"], ["mcp_executions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_raw_data_records_ws_evidence",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "mcp_server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_raw_data_records_ws_server",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "mcp_tool_id"],
            ["mcp_tools.workspace_id", "mcp_tools.id"],
            name="fk_raw_data_records_ws_tool",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "supersedes_raw_record_id"],
            ["raw_data_records.workspace_id", "raw_data_records.id"],
            name="fk_raw_data_records_ws_supersedes",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_raw_data_records_ws_id"),
    )
    op.create_index(op.f("ix_raw_data_records_content_hash"), "raw_data_records", ["content_hash"])
    op.create_index(op.f("ix_raw_data_records_domain"), "raw_data_records", ["domain"])
    op.create_index(op.f("ix_raw_data_records_evidence_id"), "raw_data_records", ["evidence_id"])
    op.create_index(
        op.f("ix_raw_data_records_gateway_execution_id"),
        "raw_data_records",
        ["gateway_execution_id"],
    )
    op.create_index(
        op.f("ix_raw_data_records_mcp_server_id"), "raw_data_records", ["mcp_server_id"]
    )
    op.create_index(op.f("ix_raw_data_records_mcp_tool_id"), "raw_data_records", ["mcp_tool_id"])
    op.create_index(
        op.f("ix_raw_data_records_provider_code"), "raw_data_records", ["provider_code"]
    )
    op.create_index(
        op.f("ix_raw_data_records_retrieval_timestamp"),
        "raw_data_records",
        ["retrieval_timestamp"],
    )
    op.create_index(op.f("ix_raw_data_records_source_id"), "raw_data_records", ["source_id"])
    op.create_index(op.f("ix_raw_data_records_workspace_id"), "raw_data_records", ["workspace_id"])

    op.create_table(
        "data_processing_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column(
            "processing_version",
            sa.String(length=32),
            server_default=sa.text("'1.0.0'"),
            nullable=False,
        ),
        sa.Column("domain", sa.String(length=40), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'received'"),
            nullable=False,
        ),
        sa.Column("raw_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("gateway_execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_identity", sa.String(length=120), nullable=False),
        sa.Column(
            "request_parameters",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "summary",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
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
            "domain IN ('sec_financials', 'financial_statements', 'market_data', 'economic_data')",
            name="ck_data_processing_runs_valid_domain",
        ),
        sa.CheckConstraint(
            "status IN ('received', 'stored', 'extracting', 'extracted', "
            "'normalizing', 'normalized', 'validating', 'validated', "
            "'requires_review', 'failed')",
            name="ck_data_processing_runs_valid_status",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["gateway_execution_id"], ["mcp_executions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "raw_record_id"],
            ["raw_data_records.workspace_id", "raw_data_records.id"],
            name="fk_data_processing_runs_ws_raw",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_data_processing_runs_ws_id"),
        sa.UniqueConstraint(
            "workspace_id",
            "idempotency_key",
            name="uq_data_processing_runs_ws_idempotency",
        ),
    )
    op.create_index(op.f("ix_data_processing_runs_domain"), "data_processing_runs", ["domain"])
    op.create_index(
        op.f("ix_data_processing_runs_gateway_execution_id"),
        "data_processing_runs",
        ["gateway_execution_id"],
    )
    op.create_index(
        op.f("ix_data_processing_runs_raw_record_id"),
        "data_processing_runs",
        ["raw_record_id"],
    )
    op.create_index(
        op.f("ix_data_processing_runs_source_id"), "data_processing_runs", ["source_id"]
    )
    op.create_index(op.f("ix_data_processing_runs_status"), "data_processing_runs", ["status"])
    op.create_index(
        op.f("ix_data_processing_runs_workspace_id"), "data_processing_runs", ["workspace_id"]
    )

    op.create_table(
        "data_processing_stages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stage_name", sa.String(length=64), nullable=False),
        sa.Column("stage_order", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("records_in", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("records_out", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("records_failed", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "stage_output",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "error_details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'skipped')",
            name="ck_data_processing_stages_valid_stage_status",
        ),
        sa.CheckConstraint("stage_order >= 1", name="ck_data_processing_stages_positive_order"),
        sa.CheckConstraint(
            "records_in >= 0 AND records_out >= 0 AND records_failed >= 0",
            name="ck_data_processing_stages_non_negative_counts",
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["data_processing_runs.workspace_id", "data_processing_runs.id"],
            name="fk_data_processing_stages_ws_run",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workspace_id",
            "run_id",
            "stage_name",
            name="uq_data_processing_stages_ws_run_stage",
        ),
    )
    op.create_index(op.f("ix_data_processing_stages_run_id"), "data_processing_stages", ["run_id"])
    op.create_index(
        op.f("ix_data_processing_stages_workspace_id"),
        "data_processing_stages",
        ["workspace_id"],
    )

    op.create_table(
        "validation_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("raw_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("validation_status", sa.String(length=32), nullable=False),
        sa.Column("validator_version", sa.String(length=32), nullable=False),
        sa.Column(
            "rules_executed",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "errors",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "warnings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "unresolved_issues",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "observation_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "validated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "validation_status IN ("
            "'pending', 'valid', 'valid_with_warnings', 'invalid', 'requires_review'"
            ")",
            name="ck_validation_results_valid_outcome",
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "raw_record_id"],
            ["raw_data_records.workspace_id", "raw_data_records.id"],
            name="fk_validation_results_ws_raw",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["data_processing_runs.workspace_id", "data_processing_runs.id"],
            name="fk_validation_results_ws_run",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_validation_results_ws_id"),
    )
    op.create_index(op.f("ix_validation_results_entity_id"), "validation_results", ["entity_id"])
    op.create_index(
        op.f("ix_validation_results_entity_type"), "validation_results", ["entity_type"]
    )
    op.create_index(
        op.f("ix_validation_results_raw_record_id"), "validation_results", ["raw_record_id"]
    )
    op.create_index(op.f("ix_validation_results_run_id"), "validation_results", ["run_id"])
    op.create_index(
        op.f("ix_validation_results_validation_status"),
        "validation_results",
        ["validation_status"],
    )
    op.create_index(
        op.f("ix_validation_results_workspace_id"), "validation_results", ["workspace_id"]
    )

    op.create_table(
        "reconciliation_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("subject_key", sa.String(length=160), nullable=False),
        sa.Column("metric_code", sa.String(length=80), nullable=False),
        sa.Column("period_key", sa.String(length=80), nullable=False),
        sa.Column(
            "compared_observation_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("selected_observation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "comparison_criteria",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("conflict_status", sa.String(length=32), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False),
        sa.Column(
            "reconciled_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "conflict_status IN ('no_conflict', 'resolved', 'restated', "
            "'unresolved_conflict', 'incompatible_comparison')",
            name="ck_reconciliation_records_valid_status",
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["data_processing_runs.workspace_id", "data_processing_runs.id"],
            name="fk_reconciliation_records_ws_run",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_reconciliation_records_ws_id"),
    )
    op.create_index(
        op.f("ix_reconciliation_records_conflict_status"),
        "reconciliation_records",
        ["conflict_status"],
    )
    op.create_index(
        op.f("ix_reconciliation_records_entity_type"),
        "reconciliation_records",
        ["entity_type"],
    )
    op.create_index(
        op.f("ix_reconciliation_records_metric_code"),
        "reconciliation_records",
        ["metric_code"],
    )
    op.create_index(
        op.f("ix_reconciliation_records_period_key"), "reconciliation_records", ["period_key"]
    )
    op.create_index(op.f("ix_reconciliation_records_run_id"), "reconciliation_records", ["run_id"])
    op.create_index(
        op.f("ix_reconciliation_records_subject_key"),
        "reconciliation_records",
        ["subject_key"],
    )
    op.create_index(
        op.f("ix_reconciliation_records_workspace_id"),
        "reconciliation_records",
        ["workspace_id"],
    )

    op.create_table(
        "calculation_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("security_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metric_name", sa.String(length=80), nullable=False),
        sa.Column("formula", sa.String(length=240), nullable=False),
        sa.Column("formula_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "input_observation_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "input_values",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "input_units",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "reporting_periods",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("currency", sa.String(length=10), nullable=True),
        sa.Column("output_value", sa.Numeric(precision=24, scale=6), nullable=True),
        sa.Column("output_unit", sa.String(length=32), nullable=True),
        sa.Column("validation_status", sa.String(length=32), nullable=False),
        sa.Column(
            "warnings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("calculated_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "calculated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('valid', 'unavailable', 'invalid_input', 'zero_denominator', "
            "'incompatible_periods', 'incompatible_units', 'currency_mismatch')",
            name="ck_calculation_records_valid_status",
        ),
        sa.ForeignKeyConstraint(["calculated_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["currency"], ["ref_currencies.code"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_calculation_records_ws_company",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_calculation_records_ws_evidence",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "security_id"],
            ["securities.workspace_id", "securities.id"],
            name="fk_calculation_records_ws_security",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_calculation_records_ws_id"),
    )
    op.create_index(
        op.f("ix_calculation_records_company_id"), "calculation_records", ["company_id"]
    )
    op.create_index(
        op.f("ix_calculation_records_metric_name"), "calculation_records", ["metric_name"]
    )
    op.create_index(
        op.f("ix_calculation_records_security_id"), "calculation_records", ["security_id"]
    )
    op.create_index(op.f("ix_calculation_records_status"), "calculation_records", ["status"])
    op.create_index(
        op.f("ix_calculation_records_workspace_id"), "calculation_records", ["workspace_id"]
    )

    op.create_table(
        "data_lineage_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("raw_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("gateway_execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("validation_result_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reconciliation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("calculation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("parent_entity_type", sa.String(length=48), nullable=True),
        sa.Column("parent_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "transformations",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "lineage_version",
            sa.String(length=32),
            server_default=sa.text("'1.0.0'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["gateway_execution_id"], ["mcp_executions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "calculation_id"],
            ["calculation_records.workspace_id", "calculation_records.id"],
            name="fk_data_lineage_links_ws_calculation",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_data_lineage_links_ws_evidence",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "raw_record_id"],
            ["raw_data_records.workspace_id", "raw_data_records.id"],
            name="fk_data_lineage_links_ws_raw",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "reconciliation_id"],
            ["reconciliation_records.workspace_id", "reconciliation_records.id"],
            name="fk_data_lineage_links_ws_reconciliation",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["data_processing_runs.workspace_id", "data_processing_runs.id"],
            name="fk_data_lineage_links_ws_run",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "validation_result_id"],
            ["validation_results.workspace_id", "validation_results.id"],
            name="fk_data_lineage_links_ws_validation",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_data_lineage_links_calculation_id"), "data_lineage_links", ["calculation_id"]
    )
    op.create_index(op.f("ix_data_lineage_links_entity_id"), "data_lineage_links", ["entity_id"])
    op.create_index(
        op.f("ix_data_lineage_links_entity_type"), "data_lineage_links", ["entity_type"]
    )
    op.create_index(
        op.f("ix_data_lineage_links_evidence_id"), "data_lineage_links", ["evidence_id"]
    )
    op.create_index(
        op.f("ix_data_lineage_links_gateway_execution_id"),
        "data_lineage_links",
        ["gateway_execution_id"],
    )
    op.create_index(
        op.f("ix_data_lineage_links_raw_record_id"), "data_lineage_links", ["raw_record_id"]
    )
    op.create_index(
        op.f("ix_data_lineage_links_reconciliation_id"),
        "data_lineage_links",
        ["reconciliation_id"],
    )
    op.create_index(op.f("ix_data_lineage_links_run_id"), "data_lineage_links", ["run_id"])
    op.create_index(op.f("ix_data_lineage_links_source_id"), "data_lineage_links", ["source_id"])
    op.create_index(
        op.f("ix_data_lineage_links_validation_result_id"),
        "data_lineage_links",
        ["validation_result_id"],
    )
    op.create_index(
        op.f("ix_data_lineage_links_workspace_id"), "data_lineage_links", ["workspace_id"]
    )

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    # Enforce append-only immutability on raw_data_records for runtime application role.
    mutable_tables = ", ".join(_MUTABLE_PROCESSING_TABLES)
    op.execute(f"GRANT SELECT, INSERT ON raw_data_records TO {app_role};")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {mutable_tables} TO {app_role};")

    ws_predicate = (
        "NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL "
        "AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid"
    )
    for table in _PROCESSING_WORKSPACE_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT "
            f"WITH CHECK ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE "
            f"USING ({ws_predicate}) WITH CHECK ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING ({ws_predicate});"
        )


def downgrade() -> None:
    """Drop Phase 5 RLS policies, grants, and financial data processing tables."""
    for table in _PROCESSING_WORKSPACE_TABLES:
        for op_name in ("delete", "update", "insert", "select"):
            op.execute(f"DROP POLICY IF EXISTS {table}_{op_name}_policy ON {table};")

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{app_role}') THEN
                REVOKE ALL PRIVILEGES ON {", ".join(_PROCESSING_WORKSPACE_TABLES)} FROM {app_role};
            END IF;
        END
        $$;
        """  # noqa: S608
    )

    op.drop_table("data_lineage_links")
    op.drop_table("calculation_records")
    op.drop_table("reconciliation_records")
    op.drop_table("validation_results")
    op.drop_table("data_processing_stages")
    op.drop_table("data_processing_runs")
    op.drop_table("raw_data_records")
