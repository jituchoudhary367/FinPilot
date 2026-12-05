"""Add identity, workspace, membership, session, and audit tables with PostgreSQL RLS.

Revision ID: 0002_identity_workspace_rls
Revises: 0001_initial_foundation
Create Date: 2026-12-05 15:40:00
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "0002_identity_workspace_rls"
down_revision: str | Sequence[str] | None = "0001_initial_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _validated_role_name(name: str) -> str:
    if not _ROLE_NAME_RE.match(name):
        raise ValueError(f"Invalid PostgreSQL role identifier: {name!r}")
    return name


def upgrade() -> None:
    """Create Phase 2 identity/workspace tables, non-superuser role, and RLS policies."""
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "email_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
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
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('active', 'disabled')", name=op.f("ck_users_valid_status")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "workspaces",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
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
            "status IN ('active', 'inactive')", name=op.f("ck_workspaces_valid_status")
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name=op.f("fk_workspaces_owner_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workspaces")),
    )
    op.create_index(op.f("ix_workspaces_owner_id"), "workspaces", ["owner_id"], unique=False)
    op.create_index(op.f("ix_workspaces_slug"), "workspaces", ["slug"], unique=True)

    op.create_table(
        "workspace_memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "joined_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('owner', 'admin', 'member', 'viewer')",
            name=op.f("ck_workspace_memberships_valid_role"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'removed')",
            name=op.f("ck_workspace_memberships_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_workspace_memberships_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_workspace_memberships_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workspace_memberships")),
        sa.UniqueConstraint(
            "workspace_id",
            "user_id",
            name=op.f("uq_workspace_memberships_workspace_id"),
        ),
    )
    op.create_index(
        op.f("ix_workspace_memberships_user_id"),
        "workspace_memberships",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workspace_memberships_workspace_id"),
        "workspace_memberships",
        ["workspace_id"],
        unique=False,
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_activity_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
    )
    op.create_index(
        op.f("ix_user_sessions_token_hash"), "user_sessions", ["token_hash"], unique=True
    )
    op.create_index(op.f("ix_user_sessions_user_id"), "user_sessions", ["user_id"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=60), nullable=True),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column(
            "metadata_json",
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
            "outcome IN ('success', 'failure', 'denied')",
            name=op.f("ck_audit_logs_valid_outcome"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_audit_logs_actor_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_audit_logs_workspace_id_workspaces"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(op.f("ix_audit_logs_action"), "audit_logs", ["action"], unique=False)
    op.create_index(
        op.f("ix_audit_logs_actor_user_id"), "audit_logs", ["actor_user_id"], unique=False
    )
    op.create_index(op.f("ix_audit_logs_created_at"), "audit_logs", ["created_at"], unique=False)
    op.create_index(op.f("ix_audit_logs_request_id"), "audit_logs", ["request_id"], unique=False)
    op.create_index(
        op.f("ix_audit_logs_workspace_id"), "audit_logs", ["workspace_id"], unique=False
    )

    # Create non-superuser, NOBYPASSRLS runtime database role for defense-in-depth RLS.
    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    escaped_pw = settings.APP_DB_PASSWORD.replace("'", "''")

    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{app_role}') THEN
                CREATE ROLE {app_role}
                    WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT LOGIN NOBYPASSRLS
                    PASSWORD '{escaped_pw}';
            ELSE
                ALTER ROLE {app_role}
                    WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT LOGIN NOBYPASSRLS
                    PASSWORD '{escaped_pw}';
            END IF;
        END
        $$;
        """  # noqa: S608
    )
    op.execute(f"GRANT USAGE ON SCHEMA public TO {app_role};")
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON "
        f"users, workspaces, workspace_memberships, user_sessions TO {app_role};"
    )
    # Audit logs are append-only for the runtime application role.
    op.execute(f"GRANT SELECT, INSERT ON audit_logs TO {app_role};")

    # Enable and force Row-Level Security on workspace-scoped and audit tables.
    op.execute("ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE workspaces FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE workspace_memberships ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE workspace_memberships FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;")

    # workspace_memberships policies (acyclic: never queries workspaces).
    op.execute(
        """
        CREATE POLICY workspace_memberships_select_policy ON workspace_memberships
        FOR SELECT
        USING (
            (
                NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
                AND workspace_id =
                    NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
            )
            OR (
                NULLIF(current_setting('app.current_workspace_id', true), '') IS NULL
                AND NULLIF(current_setting('app.current_user_id', true), '') IS NOT NULL
                AND user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
            )
        );
        """
    )
    op.execute(
        """
        CREATE POLICY workspace_memberships_insert_policy ON workspace_memberships
        FOR INSERT
        WITH CHECK (
            NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
            AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
        );
        """
    )
    op.execute(
        """
        CREATE POLICY workspace_memberships_update_policy ON workspace_memberships
        FOR UPDATE
        USING (
            NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
            AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
        )
        WITH CHECK (
            NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
            AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
        );
        """
    )
    op.execute(
        """
        CREATE POLICY workspace_memberships_delete_policy ON workspace_memberships
        FOR DELETE
        USING (
            NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
            AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
        );
        """
    )

    # workspaces policies.
    op.execute(
        """
        CREATE POLICY workspaces_select_policy ON workspaces
        FOR SELECT
        USING (
            NULLIF(current_setting('app.current_user_id', true), '') IS NOT NULL
            AND (
                NULLIF(current_setting('app.current_workspace_id', true), '') IS NULL
                OR id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
            )
            AND (
                owner_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                OR EXISTS (
                    SELECT 1
                    FROM workspace_memberships m
                    WHERE m.workspace_id = workspaces.id
                      AND m.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                      AND m.status = 'active'
                )
            )
        );
        """
    )
    op.execute(
        """
        CREATE POLICY workspaces_insert_policy ON workspaces
        FOR INSERT
        WITH CHECK (
            NULLIF(current_setting('app.current_user_id', true), '') IS NOT NULL
            AND owner_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        );
        """
    )
    op.execute(
        """
        CREATE POLICY workspaces_update_policy ON workspaces
        FOR UPDATE
        USING (
            NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
            AND id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
        )
        WITH CHECK (
            NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
            AND id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
        );
        """
    )
    op.execute(
        """
        CREATE POLICY workspaces_delete_policy ON workspaces
        FOR DELETE
        USING (
            NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
            AND id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
            AND owner_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        );
        """
    )

    # audit_logs policies (append-only; scoped by workspace or actor).
    op.execute(
        """
        CREATE POLICY audit_logs_select_policy ON audit_logs
        FOR SELECT
        USING (
            (
                workspace_id IS NOT NULL
                AND NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL
                AND workspace_id =
                    NULLIF(current_setting('app.current_workspace_id', true), '')::uuid
            )
            OR (
                workspace_id IS NULL
                AND NULLIF(current_setting('app.current_user_id', true), '') IS NOT NULL
                AND actor_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
            )
        );
        """
    )
    op.execute(
        """
        CREATE POLICY audit_logs_insert_policy ON audit_logs
        FOR INSERT
        WITH CHECK (true);
        """
    )


def downgrade() -> None:
    """Drop RLS policies, runtime grants, and Phase 2 tables."""
    for policy in (
        "audit_logs_insert_policy ON audit_logs",
        "audit_logs_select_policy ON audit_logs",
        "workspaces_delete_policy ON workspaces",
        "workspaces_update_policy ON workspaces",
        "workspaces_insert_policy ON workspaces",
        "workspaces_select_policy ON workspaces",
        "workspace_memberships_delete_policy ON workspace_memberships",
        "workspace_memberships_update_policy ON workspace_memberships",
        "workspace_memberships_insert_policy ON workspace_memberships",
        "workspace_memberships_select_policy ON workspace_memberships",
    ):
        op.execute(f"DROP POLICY IF EXISTS {policy};")

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{app_role}') THEN
                REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM {app_role};
                REVOKE USAGE ON SCHEMA public FROM {app_role};
            END IF;
        END
        $$;
        """  # noqa: S608
    )

    op.drop_index(op.f("ix_audit_logs_workspace_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_request_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_created_at"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_actor_user_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_action"), table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index(op.f("ix_user_sessions_user_id"), table_name="user_sessions")
    op.drop_index(op.f("ix_user_sessions_token_hash"), table_name="user_sessions")
    op.drop_table("user_sessions")

    op.drop_index(op.f("ix_workspace_memberships_workspace_id"), table_name="workspace_memberships")
    op.drop_index(op.f("ix_workspace_memberships_user_id"), table_name="workspace_memberships")
    op.drop_table("workspace_memberships")

    op.drop_index(op.f("ix_workspaces_slug"), table_name="workspaces")
    op.drop_index(op.f("ix_workspaces_owner_id"), table_name="workspaces")
    op.drop_table("workspaces")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
