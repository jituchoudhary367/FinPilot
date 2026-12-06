"""Add Phase 9 Research Reports, Versions, Exports, Sharing, and ResearchRun UX fields.

Revision ID: 0008_research_reports_delivery
Revises: 0007_guardrails_evaluations_qa
Create Date: 2026-12-06 15:25:00
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "0008_research_reports_delivery"
down_revision: str | Sequence[str] | None = "0007_guardrails_evaluations_qa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

_REPORT_WORKSPACE_TABLES: tuple[str, ...] = (
    "research_reports",
    "research_report_versions",
    "report_exports",
    "report_shares",
)

_MUTABLE_REPORT_TABLES: tuple[str, ...] = (
    "research_reports",
    "report_shares",
)


def _validated_role_name(role_name: str) -> str:
    if not _ROLE_NAME_RE.match(role_name):
        raise ValueError(f"Unsafe PostgreSQL role name: {role_name!r}")
    return role_name


def upgrade() -> None:
    """Extend ResearchRun/QualityFeedback and add RLS-enforced Report/Export/Share tables."""
    op.add_column("research_runs", sa.Column("title", sa.String(length=200), nullable=True))
    op.add_column(
        "research_runs",
        sa.Column("is_archived", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "research_runs",
        sa.Column("parent_run_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index(op.f("ix_research_runs_is_archived"), "research_runs", ["is_archived"])
    op.create_index(op.f("ix_research_runs_parent_run_id"), "research_runs", ["parent_run_id"])
    op.create_foreign_key(
        "fk_research_runs_ws_parent",
        "research_runs",
        "research_runs",
        ["workspace_id", "parent_run_id"],
        ["workspace_id", "id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "quality_feedback",
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index(op.f("ix_quality_feedback_report_id"), "quality_feedback", ["report_id"])
    op.drop_constraint("ck_quality_feedback_valid_category", "quality_feedback", type_="check")
    op.create_check_constraint(
        "ck_quality_feedback_valid_category",
        "quality_feedback",
        "feedback_category IN ('incorrect_finding', 'missing_evidence', "
        "'misleading_interpretation', 'incorrect_calculation', "
        "'incomplete_research', 'false_risk_identification', 'incorrect_synthesis', "
        "'missing_research_area', 'incorrect_risk_assessment', 'incomplete_report', 'other')",
    )

    op.create_table(
        "research_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("research_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workflow_execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("qa_report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("parent_report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("research_category", sa.String(length=64), nullable=False),
        sa.Column("entity_label", sa.String(length=200), nullable=True),
        sa.Column("latest_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("qa_status_snapshot", sa.String(length=32), nullable=True),
        sa.Column(
            "is_approved_for_export",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(length=160), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_research_reports_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_research_reports_ws_research",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "workflow_execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_research_reports_ws_execution",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "qa_report_id"],
            ["research_qa_reports.workspace_id", "research_qa_reports.id"],
            name="fk_research_reports_ws_qa",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "parent_report_id"],
            ["research_reports.workspace_id", "research_reports.id"],
            name="fk_research_reports_ws_parent",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_research_reports_created_by",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_research_reports"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_research_reports_ws_id"),
        sa.UniqueConstraint(
            "workspace_id",
            "idempotency_key",
            name="uq_research_reports_ws_idempotency",
        ),
    )
    op.create_index(
        "ix_research_reports_ws_research",
        "research_reports",
        ["workspace_id", "research_id"],
    )
    op.create_index(op.f("ix_research_reports_workspace_id"), "research_reports", ["workspace_id"])
    op.create_index(op.f("ix_research_reports_research_id"), "research_reports", ["research_id"])
    op.create_index(
        op.f("ix_research_reports_research_category"),
        "research_reports",
        ["research_category"],
    )
    op.create_index(
        op.f("ix_research_reports_qa_status_snapshot"),
        "research_reports",
        ["qa_status_snapshot"],
    )
    op.create_index(op.f("ix_research_reports_created_at"), "research_reports", ["created_at"])

    op.create_table(
        "research_report_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("research_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("qa_report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column(
            "generation_mode",
            sa.String(length=32),
            server_default=sa.text("'standard'"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column(
            "report_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "section_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "agent_versions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "evidence_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "calculation_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "generation_mode IN ('standard', 'diagnostic_draft')",
            name="ck_report_versions_valid_mode",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_report_versions_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "report_id"],
            ["research_reports.workspace_id", "research_reports.id"],
            name="fk_report_versions_ws_report",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_report_versions_ws_research",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_research_report_versions"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_report_versions_ws_id"),
        sa.UniqueConstraint(
            "workspace_id",
            "report_id",
            "version_number",
            name="uq_report_versions_ws_report_ver",
        ),
    )
    op.create_index(
        op.f("ix_research_report_versions_workspace_id"),
        "research_report_versions",
        ["workspace_id"],
    )
    op.create_index(
        op.f("ix_research_report_versions_report_id"),
        "research_report_versions",
        ["report_id"],
    )
    op.create_index(
        op.f("ix_research_report_versions_research_id"),
        "research_report_versions",
        ["research_id"],
    )
    op.create_index(
        op.f("ix_research_report_versions_created_at"),
        "research_report_versions",
        ["created_at"],
    )

    op.create_table(
        "report_exports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_version", sa.Integer(), nullable=False),
        sa.Column("export_format", sa.String(length=24), nullable=False),
        sa.Column("dataset_key", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=80), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("exported_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "export_format IN ('pdf', 'markdown', 'csv')",
            name="ck_report_exports_valid_format",
        ),
        sa.CheckConstraint(
            "status IN ('completed', 'failed', 'blocked')",
            name="ck_report_exports_valid_status",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_report_exports_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "report_id"],
            ["research_reports.workspace_id", "research_reports.id"],
            name="fk_report_exports_ws_report",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_report_exports"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_report_exports_ws_id"),
    )
    op.create_index(op.f("ix_report_exports_workspace_id"), "report_exports", ["workspace_id"])
    op.create_index(op.f("ix_report_exports_report_id"), "report_exports", ["report_id"])
    op.create_index(op.f("ix_report_exports_created_at"), "report_exports", ["created_at"])

    op.create_table(
        "report_shares",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shared_with_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shared_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "access_level",
            sa.String(length=24),
            server_default=sa.text("'view'"),
            nullable=False,
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("is_revoked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("revoked_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "access_level IN ('view', 'comment')",
            name="ck_report_shares_valid_access",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_report_shares_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "report_id"],
            ["research_reports.workspace_id", "research_reports.id"],
            name="fk_report_shares_ws_report",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shared_with_user_id"],
            ["users.id"],
            name="fk_report_shares_shared_with",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shared_by_user_id"],
            ["users.id"],
            name="fk_report_shares_shared_by",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_report_shares"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_report_shares_ws_id"),
    )
    op.create_index("ix_report_shares_ws_report", "report_shares", ["workspace_id", "report_id"])
    op.create_index(op.f("ix_report_shares_workspace_id"), "report_shares", ["workspace_id"])
    op.create_index(op.f("ix_report_shares_report_id"), "report_shares", ["report_id"])
    op.create_index(
        op.f("ix_report_shares_shared_with_user_id"), "report_shares", ["shared_with_user_id"]
    )
    op.create_index(op.f("ix_report_shares_is_revoked"), "report_shares", ["is_revoked"])
    op.create_index(op.f("ix_report_shares_created_at"), "report_shares", ["created_at"])

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    op.execute(f"GRANT SELECT, INSERT ON research_report_versions, report_exports TO {app_role};")
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON research_reports, report_shares TO {app_role};"
    )

    ws_predicate = (
        "NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL "
        "AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid"
    )
    for table in _REPORT_WORKSPACE_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT "
            f"WITH CHECK ({ws_predicate});"
        )
        if table in _MUTABLE_REPORT_TABLES:
            op.execute(
                f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE "
                f"USING ({ws_predicate}) WITH CHECK ({ws_predicate});"
            )
            op.execute(
                f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING ({ws_predicate});"
            )


def downgrade() -> None:
    """Revert Phase 9 schema changes cleanly."""
    for table in _REPORT_WORKSPACE_TABLES:
        ops = (
            ("delete", "update", "insert", "select")
            if table in _MUTABLE_REPORT_TABLES
            else ("insert", "select")
        )
        for op_name in ops:
            op.execute(f"DROP POLICY IF EXISTS {table}_{op_name}_policy ON {table};")

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    all_tables = ", ".join(_REPORT_WORKSPACE_TABLES)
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

    op.drop_table("report_shares")
    op.drop_table("report_exports")
    op.drop_table("research_report_versions")
    op.drop_table("research_reports")

    op.drop_constraint("ck_quality_feedback_valid_category", "quality_feedback", type_="check")
    op.create_check_constraint(
        "ck_quality_feedback_valid_category",
        "quality_feedback",
        "feedback_category IN ('incorrect_finding', 'missing_evidence', "
        "'misleading_interpretation', 'incorrect_calculation', "
        "'incomplete_research', 'false_risk_identification', 'incorrect_synthesis')",
    )
    op.drop_index(op.f("ix_quality_feedback_report_id"), table_name="quality_feedback")
    op.drop_column("quality_feedback", "report_id")

    op.drop_constraint("fk_research_runs_ws_parent", "research_runs", type_="foreignkey")
    op.drop_index(op.f("ix_research_runs_parent_run_id"), table_name="research_runs")
    op.drop_index(op.f("ix_research_runs_is_archived"), table_name="research_runs")
    op.drop_column("research_runs", "parent_run_id")
    op.drop_column("research_runs", "is_archived")
    op.drop_column("research_runs", "title")
