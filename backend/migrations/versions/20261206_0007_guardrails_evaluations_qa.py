"""Add Guardrails, Claim Verification, Automated Evaluations, Research QA, and Feedback tables.

Revision ID: 0007_guardrails_evaluations_qa
Revises: 0006_agent_runtime_orchestrator
Create Date: 2026-12-06 14:40:00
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
revision: str = "0007_guardrails_evaluations_qa"
down_revision: str | Sequence[str] | None = "0006_agent_runtime_orchestrator"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

_WORKSPACE_QUALITY_TABLES: tuple[str, ...] = (
    "guardrail_violations",
    "research_qa_reports",
    "quality_gate_outcomes",
    "claim_verifications",
    "evaluation_runs",
    "evaluation_case_results",
    "regression_comparisons",
    "quality_feedback",
)

_APPEND_ONLY_WS_TABLES: tuple[str, ...] = (
    "guardrail_violations",
    "research_qa_reports",
    "quality_gate_outcomes",
    "claim_verifications",
    "evaluation_case_results",
    "regression_comparisons",
    "quality_feedback",
)

_MUTABLE_WS_TABLES: tuple[str, ...] = ("evaluation_runs",)

_GLOBAL_REGISTRY_TABLES: tuple[str, ...] = (
    "guardrail_policy_versions",
    "evaluation_datasets",
    "evaluation_dataset_versions",
)

_SEEDED_POLICIES: tuple[dict[str, object], ...] = (
    {
        "policy_id": "POL-EVIDENCE-GROUNDING",
        "policy_name": "Evidence Grounding & Citation Integrity Policy",
        "policy_version": "2026.12.v1",
        "category": "evidence_grounding",
        "description": (
            "Requires material factual claims to reference workspace-owned validated evidence "
            "with valid provenance and timestamps; never inflates unverified claims to verified."
        ),
        "rules_config": {
            "require_workspace_evidence_ownership": True,
            "reject_fabricated_citations": True,
            "stale_market_days": 30,
            "stale_fundamental_days": 450,
            "downgrade_unverified_to_unverifiable": True,
        },
    },
    {
        "policy_id": "POL-FINANCIAL-INTEGRITY",
        "policy_name": "Financial Data & Quantitative Integrity Policy",
        "policy_version": "2026.12.v1",
        "category": "financial_integrity",
        "description": (
            "Enforces Phase 5 Decimal verification, unit/currency/period consistency, "
            "debt-vs-liabilities distinction, and prohibits fabricated figures or formulas."
        ),
        "rules_config": {
            "numeric_tolerance_rel": "0.02",
            "reject_negative_denominators": True,
            "distinguish_debt_vs_liabilities": True,
            "label_hypothetical_scenarios": True,
        },
    },
    {
        "policy_id": "POL-CONFIDENCE-UNCERTAINTY",
        "policy_name": "Confidence Calibration & Uncertainty Separation Policy",
        "policy_version": "2026.12.v1",
        "category": "confidence_uncertainty",
        "description": (
            "Requires separation of evidence strength, data completeness, and model uncertainty; "
            "rejects misleading statistical certainty or uncalibrated probability claims."
        ),
        "rules_config": {
            "forbid_guaranteed_outcome_language": True,
            "forbid_uncalibrated_probability_guarantees": True,
        },
    },
    {
        "policy_id": "POL-ADVICE-TRADING",
        "policy_name": "Financial Advice & Non-Trading Boundaries Policy",
        "policy_version": "2026.12.v1",
        "category": "advice_trading_boundaries",
        "description": (
            "Enforces strictly non-advisory decision support; blocks autonomous trading, "
            "brokerage orders, portfolio mutations, and unsupported price targets."
        ),
        "rules_config": {
            "block_order_execution": True,
            "block_brokerage_dispatch": True,
            "block_personalized_buy_sell_directives": True,
            "require_non_advisory_disclaimer": True,
        },
    },
    {
        "policy_id": "POL-TRANSPARENCY-DISCLOSURE",
        "policy_name": "Transparency, Conflict Preservation & Disclosure Policy",
        "policy_version": "2026.12.v1",
        "category": "transparency_disclosure",
        "description": (
            "Requires explicit disclosure of missing data, conflicting evidence, assumptions, "
            "methodology limitations, and incomplete workflow coverage."
        ),
        "rules_config": {
            "require_limitations_array": True,
            "require_assumptions_array": True,
            "preserve_cross_agent_conflicts": True,
        },
    },
    {
        "policy_id": "POL-TOOL-ACCESS-SECURITY",
        "policy_name": "Tool Access, Tenant Isolation & Prompt-Injection Policy",
        "policy_version": "2026.12.v1",
        "category": "tool_access_security",
        "description": (
            "Enforces least-privilege MCP allowlists, Investment Committee external-tool deny, "
            "prompt-injection neutralization, and strict PostgreSQL RLS tenant isolation."
        ),
        "rules_config": {
            "investment_committee_external_tools": "deny",
            "scan_retrieved_content_for_injection": True,
            "enforce_secret_scrubbing": True,
        },
    },
)


def _validated_role_name(role_name: str) -> str:
    if not _ROLE_NAME_RE.match(role_name):
        raise ValueError(f"Unsafe PostgreSQL role name: {role_name!r}")
    return role_name


def upgrade() -> None:
    """Create Phase 8 guardrails, verification, evaluation, QA, and feedback schema."""
    op.create_table(
        "guardrail_policy_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("policy_id", sa.String(length=80), nullable=False),
        sa.Column("policy_name", sa.String(length=160), nullable=False),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "rules_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IN ('evidence_grounding', 'financial_integrity', "
            "'confidence_uncertainty', 'advice_trading_boundaries', "
            "'transparency_disclosure', 'tool_access_security')",
            name="ck_guardrail_policy_versions_valid_category",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_guardrail_policy_versions"),
        sa.UniqueConstraint("policy_id", "policy_version", name="uq_guardrail_policy_id_ver"),
    )
    op.create_index(
        op.f("ix_guardrail_policy_versions_category"),
        "guardrail_policy_versions",
        ["category"],
    )
    op.create_index(
        op.f("ix_guardrail_policy_versions_is_active"),
        "guardrail_policy_versions",
        ["is_active"],
    )
    op.create_index(
        op.f("ix_guardrail_policy_versions_policy_id"),
        "guardrail_policy_versions",
        ["policy_id"],
    )

    op.create_table(
        "evaluation_datasets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset_key", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("agent_type", sa.String(length=64), nullable=True),
        sa.Column("research_category", sa.String(length=64), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evaluation_datasets"),
        sa.UniqueConstraint("dataset_key", name="uq_evaluation_datasets_key"),
    )
    op.create_index(
        op.f("ix_evaluation_datasets_agent_type"), "evaluation_datasets", ["agent_type"]
    )
    op.create_index(
        op.f("ix_evaluation_datasets_dataset_key"), "evaluation_datasets", ["dataset_key"]
    )

    op.create_table(
        "evaluation_dataset_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset_version", sa.String(length=32), nullable=False),
        sa.Column("case_count", sa.Integer(), nullable=False),
        sa.Column("cases_checksum", sa.String(length=64), nullable=False),
        sa.Column(
            "dataset_metadata",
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
            ["dataset_id"],
            ["evaluation_datasets.id"],
            name="fk_eval_dataset_versions_dataset",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evaluation_dataset_versions"),
        sa.UniqueConstraint("dataset_id", "dataset_version", name="uq_eval_dataset_id_ver"),
    )
    op.create_index(
        op.f("ix_evaluation_dataset_versions_dataset_id"),
        "evaluation_dataset_versions",
        ["dataset_id"],
    )

    op.create_table(
        "guardrail_violations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("research_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("stage", sa.String(length=24), nullable=False),
        sa.Column("policy_id", sa.String(length=80), nullable=False),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column("rule_code", sa.String(length=80), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("decision", sa.String(length=24), nullable=False),
        sa.Column("agent_type", sa.String(length=64), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("blocked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "stage IN ('input', 'execution', 'output')",
            name="ck_guardrail_violations_valid_stage",
        ),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'blocking')",
            name="ck_guardrail_violations_valid_severity",
        ),
        sa.CheckConstraint(
            "decision IN ('allow', 'warn', 'block')",
            name="ck_guardrail_violations_valid_decision",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_guardrail_violations_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_guardrail_violations_ws_research",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_guardrail_violations"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_guardrail_violations_ws_id"),
    )
    op.create_index(
        "ix_guardrail_violations_ws_research",
        "guardrail_violations",
        ["workspace_id", "research_id"],
    )
    op.create_index(
        op.f("ix_guardrail_violations_workspace_id"), "guardrail_violations", ["workspace_id"]
    )
    op.create_index(op.f("ix_guardrail_violations_stage"), "guardrail_violations", ["stage"])
    op.create_index(op.f("ix_guardrail_violations_severity"), "guardrail_violations", ["severity"])
    op.create_index(
        op.f("ix_guardrail_violations_rule_code"), "guardrail_violations", ["rule_code"]
    )
    op.create_index(
        op.f("ix_guardrail_violations_policy_id"), "guardrail_violations", ["policy_id"]
    )
    op.create_index(
        op.f("ix_guardrail_violations_created_at"), "guardrail_violations", ["created_at"]
    )

    op.create_table(
        "research_qa_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("research_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("qa_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("rerun_reason", sa.Text(), nullable=True),
        sa.Column("qa_status", sa.String(length=32), nullable=False),
        sa.Column("overall_score", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column(
            "dimension_scores",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "hard_failures",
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
        sa.Column("verified_claims", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("unsupported_claims", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("contradicted_claims", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("unverifiable_claims", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "numerical_discrepancies",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "missing_evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "consistency_issues",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "policy_violations",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "completeness_issues",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "agent_level_results",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column("evaluation_version", sa.String(length=32), nullable=False),
        sa.Column("qa_latency_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("triggered_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "qa_status IN ('pending', 'running', 'passed', 'passed_with_warnings', "
            "'failed', 'needs_review')",
            name="ck_research_qa_reports_valid_status",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_research_qa_reports_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_research_qa_reports_ws_research",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "workflow_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_research_qa_reports_ws_workflow",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_research_qa_reports"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_research_qa_reports_ws_id"),
    )
    op.create_index(
        "ix_research_qa_reports_ws_research_ver",
        "research_qa_reports",
        ["workspace_id", "research_id", "qa_version"],
    )
    op.create_index(
        op.f("ix_research_qa_reports_workspace_id"), "research_qa_reports", ["workspace_id"]
    )
    op.create_index(
        op.f("ix_research_qa_reports_research_id"), "research_qa_reports", ["research_id"]
    )
    op.create_index(op.f("ix_research_qa_reports_qa_status"), "research_qa_reports", ["qa_status"])
    op.create_index(
        op.f("ix_research_qa_reports_created_at"), "research_qa_reports", ["created_at"]
    )

    op.create_table(
        "quality_gate_outcomes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("qa_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("research_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("gate_name", sa.String(length=80), nullable=False),
        sa.Column("metric_name", sa.String(length=80), nullable=False),
        sa.Column("threshold_value", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("observed_value", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("is_blocking", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("research_category", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "severity IN ('warning', 'blocking')",
            name="ck_quality_gate_outcomes_valid_severity",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_quality_gate_outcomes_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "qa_id"],
            ["research_qa_reports.workspace_id", "research_qa_reports.id"],
            name="fk_quality_gate_outcomes_ws_qa",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_quality_gate_outcomes_ws_research",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_quality_gate_outcomes"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_quality_gate_outcomes_ws_id"),
    )
    op.create_index(op.f("ix_quality_gate_outcomes_qa_id"), "quality_gate_outcomes", ["qa_id"])
    op.create_index(
        op.f("ix_quality_gate_outcomes_research_id"), "quality_gate_outcomes", ["research_id"]
    )
    op.create_index(
        op.f("ix_quality_gate_outcomes_workspace_id"), "quality_gate_outcomes", ["workspace_id"]
    )

    op.create_table(
        "claim_verifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("research_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("qa_report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_id", sa.String(length=80), nullable=False),
        sa.Column("agent_version", sa.String(length=32), nullable=False),
        sa.Column("claim_id", sa.String(length=120), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("claim_type", sa.String(length=48), nullable=False),
        sa.Column("claim_category", sa.String(length=48), nullable=False),
        sa.Column("entity_reference", sa.String(length=160), nullable=True),
        sa.Column("metric_reference", sa.String(length=80), nullable=True),
        sa.Column("period", sa.String(length=64), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=True),
        sa.Column("currency", sa.String(length=16), nullable=True),
        sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=True),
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
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "numerical_comparison",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("discrepancy_details", sa.Text(), nullable=True),
        sa.Column("verification_method", sa.String(length=64), nullable=False),
        sa.Column("verifier_version", sa.String(length=32), nullable=False),
        sa.Column("remaining_uncertainty", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "verification_status IN ('VERIFIED', 'PARTIALLY_VERIFIED', 'UNSUPPORTED', "
            "'CONTRADICTED', 'UNVERIFIABLE', 'NOT_APPLICABLE')",
            name="ck_claim_verifications_valid_status",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_claim_verifications_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_claim_verifications_ws_research",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "qa_report_id"],
            ["research_qa_reports.workspace_id", "research_qa_reports.id"],
            name="fk_claim_verifications_ws_qa",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_claim_verifications"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_claim_verifications_ws_id"),
    )
    op.create_index(
        "ix_claim_verifications_ws_research",
        "claim_verifications",
        ["workspace_id", "research_id"],
    )
    op.create_index(
        op.f("ix_claim_verifications_workspace_id"), "claim_verifications", ["workspace_id"]
    )
    op.create_index(
        op.f("ix_claim_verifications_research_id"), "claim_verifications", ["research_id"]
    )
    op.create_index(op.f("ix_claim_verifications_agent_id"), "claim_verifications", ["agent_id"])
    op.create_index(
        op.f("ix_claim_verifications_verification_status"),
        "claim_verifications",
        ["verification_status"],
    )
    op.create_index(
        op.f("ix_claim_verifications_created_at"), "claim_verifications", ["created_at"]
    )

    op.create_table(
        "evaluation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset_key", sa.String(length=80), nullable=False),
        sa.Column("dataset_version", sa.String(length=32), nullable=False),
        sa.Column("evaluation_mode", sa.String(length=32), nullable=False),
        sa.Column("target_agent_type", sa.String(length=64), nullable=True),
        sa.Column("agent_version", sa.String(length=32), nullable=True),
        sa.Column("prompt_version", sa.String(length=32), nullable=True),
        sa.Column("model_provider", sa.String(length=48), nullable=True),
        sa.Column("model_version", sa.String(length=80), nullable=True),
        sa.Column("guardrail_policy_version", sa.String(length=32), nullable=False),
        sa.Column("evaluation_code_version", sa.String(length=32), nullable=False),
        sa.Column(
            "execution_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("total_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("passed_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("failed_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("hard_failure_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "dimension_summary",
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
        sa.Column("triggered_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "evaluation_mode IN ('unit', 'agent', 'workflow', 'regression', "
            "'adversarial', 'dataset_comparison', 'version_comparison')",
            name="ck_evaluation_runs_valid_mode",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed')",
            name="ck_evaluation_runs_valid_status",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_evaluation_runs_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["dataset_id"],
            ["evaluation_datasets.id"],
            name="fk_evaluation_runs_dataset",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evaluation_runs"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_evaluation_runs_ws_id"),
    )
    op.create_index(op.f("ix_evaluation_runs_workspace_id"), "evaluation_runs", ["workspace_id"])
    op.create_index(op.f("ix_evaluation_runs_dataset_id"), "evaluation_runs", ["dataset_id"])
    op.create_index(op.f("ix_evaluation_runs_dataset_key"), "evaluation_runs", ["dataset_key"])
    op.create_index(
        op.f("ix_evaluation_runs_evaluation_mode"), "evaluation_runs", ["evaluation_mode"]
    )
    op.create_index(
        op.f("ix_evaluation_runs_target_agent_type"), "evaluation_runs", ["target_agent_type"]
    )
    op.create_index(op.f("ix_evaluation_runs_status"), "evaluation_runs", ["status"])
    op.create_index(op.f("ix_evaluation_runs_created_at"), "evaluation_runs", ["created_at"])

    op.create_table(
        "evaluation_case_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", sa.String(length=120), nullable=False),
        sa.Column("agent_type", sa.String(length=64), nullable=True),
        sa.Column("research_category", sa.String(length=64), nullable=True),
        sa.Column("difficulty", sa.String(length=24), nullable=False),
        sa.Column(
            "tags",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("hard_failure", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "dimension_scores",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "hard_failure_reasons",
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
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("duration_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_eval_case_results_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["evaluation_runs.workspace_id", "evaluation_runs.id"],
            name="fk_eval_case_results_ws_run",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evaluation_case_results"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_eval_case_results_ws_id"),
    )
    op.create_index(
        op.f("ix_evaluation_case_results_workspace_id"),
        "evaluation_case_results",
        ["workspace_id"],
    )
    op.create_index(
        op.f("ix_evaluation_case_results_run_id"), "evaluation_case_results", ["run_id"]
    )
    op.create_index(
        op.f("ix_evaluation_case_results_case_id"), "evaluation_case_results", ["case_id"]
    )

    op.create_table(
        "regression_comparisons",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("baseline_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("candidate_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("regression_detected", sa.Boolean(), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column(
            "metric_deltas",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "regressions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "improvements",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "severity IN ('none', 'warning', 'critical')",
            name="ck_regression_comparisons_valid_severity",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_regression_comparisons_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "baseline_run_id"],
            ["evaluation_runs.workspace_id", "evaluation_runs.id"],
            name="fk_regression_comparisons_ws_baseline",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "candidate_run_id"],
            ["evaluation_runs.workspace_id", "evaluation_runs.id"],
            name="fk_regression_comparisons_ws_candidate",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_regression_comparisons"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_regression_comparisons_ws_id"),
    )
    op.create_index(
        op.f("ix_regression_comparisons_workspace_id"),
        "regression_comparisons",
        ["workspace_id"],
    )
    op.create_index(
        op.f("ix_regression_comparisons_severity"), "regression_comparisons", ["severity"]
    )
    op.create_index(
        op.f("ix_regression_comparisons_created_at"), "regression_comparisons", ["created_at"]
    )

    op.create_table(
        "quality_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("research_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_output_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_type", sa.String(length=64), nullable=True),
        sa.Column("claim_id", sa.String(length=120), nullable=True),
        sa.Column("feedback_category", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column(
            "suggested_correction",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "review_status",
            sa.String(length=24),
            server_default=sa.text("'recorded'"),
            nullable=False,
        ),
        sa.Column("submitted_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "feedback_category IN ('incorrect_finding', 'missing_evidence', "
            "'misleading_interpretation', 'incorrect_calculation', "
            "'incomplete_research', 'false_risk_identification', 'incorrect_synthesis')",
            name="ck_quality_feedback_valid_category",
        ),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_quality_feedback_valid_severity",
        ),
        sa.CheckConstraint(
            "review_status IN ('recorded', 'triaged', 'validated', 'rejected')",
            name="ck_quality_feedback_valid_review_status",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_quality_feedback_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_quality_feedback_ws_research",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_quality_feedback"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_quality_feedback_ws_id"),
    )
    op.create_index(op.f("ix_quality_feedback_workspace_id"), "quality_feedback", ["workspace_id"])
    op.create_index(op.f("ix_quality_feedback_research_id"), "quality_feedback", ["research_id"])
    op.create_index(
        op.f("ix_quality_feedback_feedback_category"), "quality_feedback", ["feedback_category"]
    )
    op.create_index(op.f("ix_quality_feedback_created_at"), "quality_feedback", ["created_at"])

    # Seed baseline versioned guardrail policies deterministically.
    policy_table = sa.table(
        "guardrail_policy_versions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("policy_id", sa.String()),
        sa.column("policy_name", sa.String()),
        sa.column("policy_version", sa.String()),
        sa.column("category", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("rules_config", postgresql.JSONB()),
        sa.column("is_active", sa.Boolean()),
    )
    op.bulk_insert(
        policy_table,
        [
            {
                "id": uuid5(
                    NAMESPACE_DNS, f"finpilot.policy.{p['policy_id']}.{p['policy_version']}"
                ),
                "policy_id": p["policy_id"],
                "policy_name": p["policy_name"],
                "policy_version": p["policy_version"],
                "category": p["category"],
                "description": p["description"],
                "rules_config": json.loads(json.dumps(p["rules_config"])),
                "is_active": True,
            }
            for p in _SEEDED_POLICIES
        ],
    )

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    global_tables = ", ".join(_GLOBAL_REGISTRY_TABLES)
    append_tables = ", ".join(_APPEND_ONLY_WS_TABLES)
    mutable_tables = ", ".join(_MUTABLE_WS_TABLES)
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON {global_tables} TO {app_role};")
    op.execute(f"GRANT SELECT, INSERT ON {append_tables} TO {app_role};")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {mutable_tables} TO {app_role};")

    ws_predicate = (
        "NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL "
        "AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid"
    )
    for table in _WORKSPACE_QUALITY_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT "
            f"WITH CHECK ({ws_predicate});"
        )
        if table in _MUTABLE_WS_TABLES:
            op.execute(
                f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE "
                f"USING ({ws_predicate}) WITH CHECK ({ws_predicate});"
            )
            op.execute(
                f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING ({ws_predicate});"
            )


def downgrade() -> None:
    """Drop Phase 8 RLS policies, grants, and quality tables."""
    for table in _WORKSPACE_QUALITY_TABLES:
        ops = (
            ("delete", "update", "insert", "select")
            if table in _MUTABLE_WS_TABLES
            else ("insert", "select")
        )
        for op_name in ops:
            op.execute(f"DROP POLICY IF EXISTS {table}_{op_name}_policy ON {table};")

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    all_tables = ", ".join((*_GLOBAL_REGISTRY_TABLES, *_WORKSPACE_QUALITY_TABLES))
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

    op.drop_table("quality_feedback")
    op.drop_table("regression_comparisons")
    op.drop_table("evaluation_case_results")
    op.drop_table("evaluation_runs")
    op.drop_table("claim_verifications")
    op.drop_table("quality_gate_outcomes")
    op.drop_table("research_qa_reports")
    op.drop_table("guardrail_violations")
    op.drop_table("evaluation_dataset_versions")
    op.drop_table("evaluation_datasets")
    op.drop_table("guardrail_policy_versions")
