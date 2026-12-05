"""Add Phase 4 Centralized MCP Gateway tables, composite FKs, grants, and PostgreSQL RLS.

Revision ID: 0004_mcp_gateway
Revises: 0003_data_layer_source_registry
Create Date: 2026-12-05 16:40:00
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "0004_mcp_gateway"
down_revision: str | Sequence[str] | None = "0003_data_layer_source_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

_MCP_WORKSPACE_TABLES: tuple[str, ...] = (
    "mcp_servers",
    "mcp_tools",
    "mcp_tool_permissions",
    "mcp_credentials",
    "mcp_executions",
)


def _validated_role_name(name: str) -> str:
    if not _ROLE_NAME_RE.match(name):
        raise ValueError(f"Invalid PostgreSQL role identifier: {name!r}")
    return name


def upgrade() -> None:
    """Create Phase 4 MCP gateway tables, constraints, role grants, and RLS policies."""
    op.create_table(
        "mcp_servers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("provider_code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("server_type", sa.String(length=32), nullable=False),
        sa.Column("transport_type", sa.String(length=32), nullable=False),
        sa.Column(
            "connection_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("provider_category", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("trust_tier", sa.String(length=20), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "status", sa.String(length=24), server_default=sa.text("'registered'"), nullable=False
        ),
        sa.Column(
            "health_status",
            sa.String(length=32),
            server_default=sa.text("'unknown'"),
            nullable=False,
        ),
        sa.Column(
            "circuit_state",
            sa.String(length=20),
            server_default=sa.text("'closed'"),
            nullable=False,
        ),
        sa.Column("failure_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("circuit_opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "rate_limit_per_minute", sa.Integer(), server_default=sa.text("60"), nullable=False
        ),
        sa.Column("cache_ttl_seconds", sa.Integer(), server_default=sa.text("300"), nullable=False),
        sa.Column("fallback_server_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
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
            "cache_ttl_seconds >= 0", name=op.f("ck_mcp_servers_non_negative_cache_ttl")
        ),
        sa.CheckConstraint(
            "circuit_state IN ('closed', 'open', 'half_open')",
            name=op.f("ck_mcp_servers_valid_circuit_state"),
        ),
        sa.CheckConstraint(
            "rate_limit_per_minute >= 1", name=op.f("ck_mcp_servers_positive_rate_limit")
        ),
        sa.CheckConstraint(
            "server_type IN ('official', 'community_adapter', 'internal_adapter')",
            name=op.f("ck_mcp_servers_valid_server_type"),
        ),
        sa.CheckConstraint(
            "status IN ('registered', 'enabled', 'disabled', "
            "'connecting', 'connected', 'degraded', 'error')",
            name=op.f("ck_mcp_servers_valid_status"),
        ),
        sa.CheckConstraint(
            "transport_type IN ('stdio', 'streamable_http')",
            name=op.f("ck_mcp_servers_valid_transport_type"),
        ),
        sa.CheckConstraint(
            "trust_tier IN ('tier_1', 'tier_2', 'tier_3')",
            name=op.f("ck_mcp_servers_valid_trust_tier"),
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_mcp_servers_source_id_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_mcp_servers_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mcp_servers")),
        sa.UniqueConstraint("workspace_id", "id", name="uq_mcp_servers_ws_id"),
        sa.UniqueConstraint("workspace_id", "name", name="uq_mcp_servers_ws_name"),
    )
    op.create_foreign_key(
        "fk_mcp_servers_ws_fallback",
        "mcp_servers",
        "mcp_servers",
        ["workspace_id", "fallback_server_id"],
        ["workspace_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        op.f("ix_mcp_servers_provider_code"), "mcp_servers", ["provider_code"], unique=False
    )
    op.create_index(op.f("ix_mcp_servers_source_id"), "mcp_servers", ["source_id"], unique=False)
    op.create_index(op.f("ix_mcp_servers_status"), "mcp_servers", ["status"], unique=False)
    op.create_index(
        op.f("ix_mcp_servers_workspace_id"), "mcp_servers", ["workspace_id"], unique=False
    )

    op.create_table(
        "mcp_tools",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("server_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tool_name", sa.String(length=160), nullable=False),
        sa.Column("provider_code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "input_schema",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("output_schema", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "permission_classification",
            sa.String(length=40),
            server_default=sa.text("'read_only'"),
            nullable=False,
        ),
        sa.Column(
            "data_category", sa.String(length=32), server_default=sa.text("'other'"), nullable=False
        ),
        sa.Column(
            "access_mode", sa.String(length=16), server_default=sa.text("'read'"), nullable=False
        ),
        sa.Column(
            "approval_status",
            sa.String(length=24),
            server_default=sa.text("'discovered'"),
            nullable=False,
        ),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_available", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("schema_fingerprint", sa.String(length=64), nullable=False),
        sa.Column(
            "tool_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "discovered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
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
            "access_mode IN ('read', 'write')", name=op.f("ck_mcp_tools_valid_access_mode")
        ),
        sa.CheckConstraint(
            "approval_status IN ('discovered', 'pending_approval', 'approved', "
            "'disabled', 'rejected', 'schema_changed')",
            name=op.f("ck_mcp_tools_valid_approval_status"),
        ),
        sa.CheckConstraint(
            "data_category IN ("
            "'filings', 'financials', 'market_data', 'economic', 'news', 'reference', 'other'"
            ")",
            name=op.f("ck_mcp_tools_valid_data_category"),
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["users.id"],
            name=op.f("fk_mcp_tools_approved_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_tools_ws_server",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_mcp_tools_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mcp_tools")),
        sa.UniqueConstraint("workspace_id", "id", name="uq_mcp_tools_ws_id"),
        sa.UniqueConstraint(
            "workspace_id", "server_id", "tool_name", name="uq_mcp_tools_ws_srv_name"
        ),
    )
    op.create_index(
        op.f("ix_mcp_tools_approval_status"), "mcp_tools", ["approval_status"], unique=False
    )
    op.create_index(
        op.f("ix_mcp_tools_provider_code"), "mcp_tools", ["provider_code"], unique=False
    )
    op.create_index(op.f("ix_mcp_tools_server_id"), "mcp_tools", ["server_id"], unique=False)
    op.create_index(op.f("ix_mcp_tools_tool_name"), "mcp_tools", ["tool_name"], unique=False)
    op.create_index(op.f("ix_mcp_tools_workspace_id"), "mcp_tools", ["workspace_id"], unique=False)

    op.create_table(
        "mcp_tool_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_identity", sa.String(length=120), nullable=False),
        sa.Column("server_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tool_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "permission_level",
            sa.String(length=24),
            server_default=sa.text("'read_only'"),
            nullable=False,
        ),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("granted_by", postgresql.UUID(as_uuid=True), nullable=False),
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
            "permission_level IN ('read_only', 'execute')",
            name=op.f("ck_mcp_tool_permissions_valid_permission_level"),
        ),
        sa.ForeignKeyConstraint(
            ["granted_by"],
            ["users.id"],
            name=op.f("fk_mcp_tool_permissions_granted_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_tool_permissions_ws_server",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "tool_id"],
            ["mcp_tools.workspace_id", "mcp_tools.id"],
            name="fk_mcp_tool_permissions_ws_tool",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_mcp_tool_permissions_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mcp_tool_permissions")),
        sa.UniqueConstraint(
            "workspace_id",
            "agent_identity",
            "tool_id",
            name="uq_mcp_tool_permissions_ws_agent_tool",
        ),
    )
    op.create_index(
        op.f("ix_mcp_tool_permissions_agent_identity"),
        "mcp_tool_permissions",
        ["agent_identity"],
        unique=False,
    )
    op.create_index(
        op.f("ix_mcp_tool_permissions_server_id"),
        "mcp_tool_permissions",
        ["server_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_mcp_tool_permissions_tool_id"), "mcp_tool_permissions", ["tool_id"], unique=False
    )
    op.create_index(
        op.f("ix_mcp_tool_permissions_workspace_id"),
        "mcp_tool_permissions",
        ["workspace_id"],
        unique=False,
    )

    op.create_table(
        "mcp_credentials",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("server_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("credential_name", sa.String(length=80), nullable=False),
        sa.Column("encrypted_secret", sa.Text(), nullable=False),
        sa.Column(
            "injection_target",
            sa.String(length=32),
            server_default=sa.text("'header'"),
            nullable=False,
        ),
        sa.Column(
            "target_key",
            sa.String(length=80),
            server_default=sa.text("'X-API-Key'"),
            nullable=False,
        ),
        sa.Column("key_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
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
            "key_version >= 1", name=op.f("ck_mcp_credentials_positive_key_version")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_mcp_credentials_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_credentials_ws_server",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_mcp_credentials_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mcp_credentials")),
        sa.UniqueConstraint(
            "workspace_id",
            "server_id",
            "credential_name",
            name="uq_mcp_credentials_ws_srv_name",
        ),
    )
    op.create_index(
        op.f("ix_mcp_credentials_server_id"), "mcp_credentials", ["server_id"], unique=False
    )
    op.create_index(
        op.f("ix_mcp_credentials_workspace_id"), "mcp_credentials", ["workspace_id"], unique=False
    )

    op.create_table(
        "mcp_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("caller_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_identity", sa.String(length=120), nullable=False),
        sa.Column("server_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tool_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_code", sa.String(length=64), nullable=False),
        sa.Column("original_provider_code", sa.String(length=64), nullable=False),
        sa.Column("fallback_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("execution_status", sa.String(length=24), nullable=False),
        sa.Column("validation_status", sa.String(length=24), nullable=False),
        sa.Column("cache_status", sa.String(length=16), nullable=False),
        sa.Column("retry_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("error_category", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "request_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "response_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "cache_status IN ('hit', 'miss', 'bypass')",
            name=op.f("ck_mcp_executions_valid_cache_status"),
        ),
        sa.CheckConstraint(
            "duration_ms >= 0", name=op.f("ck_mcp_executions_non_negative_duration")
        ),
        sa.CheckConstraint(
            "execution_status IN ('success', 'failed', 'timeout', 'rate_limited', "
            "'circuit_open', 'validation_failed', 'unauthorized')",
            name=op.f("ck_mcp_executions_valid_execution_status"),
        ),
        sa.CheckConstraint(
            "retry_count >= 0", name=op.f("ck_mcp_executions_non_negative_retry_count")
        ),
        sa.CheckConstraint(
            "validation_status IN ('valid', 'invalid', 'unvalidated')",
            name=op.f("ck_mcp_executions_valid_validation_status"),
        ),
        sa.ForeignKeyConstraint(
            ["caller_user_id"],
            ["users.id"],
            name=op.f("fk_mcp_executions_caller_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_executions_ws_server",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "tool_id"],
            ["mcp_tools.workspace_id", "mcp_tools.id"],
            name="fk_mcp_executions_ws_tool",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_mcp_executions_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mcp_executions")),
    )
    op.create_index(
        op.f("ix_mcp_executions_agent_identity"), "mcp_executions", ["agent_identity"], unique=False
    )
    op.create_index(
        op.f("ix_mcp_executions_caller_user_id"), "mcp_executions", ["caller_user_id"], unique=False
    )
    op.create_index(
        op.f("ix_mcp_executions_correlation_id"), "mcp_executions", ["correlation_id"], unique=False
    )
    op.create_index(
        op.f("ix_mcp_executions_execution_status"),
        "mcp_executions",
        ["execution_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_mcp_executions_provider_code"), "mcp_executions", ["provider_code"], unique=False
    )
    op.create_index(
        op.f("ix_mcp_executions_requested_at"), "mcp_executions", ["requested_at"], unique=False
    )
    op.create_index(
        op.f("ix_mcp_executions_server_id"), "mcp_executions", ["server_id"], unique=False
    )
    op.create_index(op.f("ix_mcp_executions_tool_id"), "mcp_executions", ["tool_id"], unique=False)
    op.create_index(
        op.f("ix_mcp_executions_workspace_id"), "mcp_executions", ["workspace_id"], unique=False
    )

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON {', '.join(_MCP_WORKSPACE_TABLES)} TO {app_role};"
    )

    ws_predicate = (
        "NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL "
        "AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid"
    )
    for table in _MCP_WORKSPACE_TABLES:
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
    """Drop Phase 4 RLS policies, grants, and MCP gateway tables."""
    for table in _MCP_WORKSPACE_TABLES:
        for op_name in ("delete", "update", "insert", "select"):
            op.execute(f"DROP POLICY IF EXISTS {table}_{op_name}_policy ON {table};")

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{app_role}') THEN
                REVOKE ALL PRIVILEGES ON {", ".join(_MCP_WORKSPACE_TABLES)} FROM {app_role};
            END IF;
        END
        $$;
        """  # noqa: S608
    )

    op.drop_table("mcp_executions")
    op.drop_table("mcp_credentials")
    op.drop_table("mcp_tool_permissions")
    op.drop_table("mcp_tools")
    op.drop_table("mcp_servers")
