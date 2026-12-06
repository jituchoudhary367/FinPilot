"""SQLAlchemy ORM models for guardrails, claim verification, evaluations, QA, and feedback."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class GuardrailPolicyVersion(Base):
    """Versioned financial research safety and governance policy registry record."""

    __tablename__ = "guardrail_policy_versions"
    __table_args__ = (
        UniqueConstraint("policy_id", "policy_version", name="uq_guardrail_policy_id_ver"),
        CheckConstraint(
            "category IN ('evidence_grounding', 'financial_integrity', "
            "'confidence_uncertainty', 'advice_trading_boundaries', "
            "'transparency_disclosure', 'tool_access_security')",
            name="ck_guardrail_policy_versions_valid_category",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    policy_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    policy_name: Mapped[str] = mapped_column(String(160), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    rules_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class GuardrailViolation(Base):
    """Append-only workspace-scoped guardrail enforcement event."""

    __tablename__ = "guardrail_violations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_guardrail_violations_ws_id"),
        CheckConstraint(
            "stage IN ('input', 'execution', 'output')",
            name="ck_guardrail_violations_valid_stage",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'blocking')",
            name="ck_guardrail_violations_valid_severity",
        ),
        CheckConstraint(
            "decision IN ('allow', 'warn', 'block')",
            name="ck_guardrail_violations_valid_decision",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_guardrail_violations_ws_research",
            ondelete="CASCADE",
        ),
        Index("ix_guardrail_violations_ws_research", "workspace_id", "research_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    research_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    agent_execution_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    stage: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    policy_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    rule_code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    agent_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    actor_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), index=True
    )


class ResearchQAReport(Base):
    """Append-only versioned Research QA report per research execution or re-evaluation."""

    __tablename__ = "research_qa_reports"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_research_qa_reports_ws_id"),
        CheckConstraint(
            "qa_status IN ('pending', 'running', 'passed', 'passed_with_warnings', "
            "'failed', 'needs_review')",
            name="ck_research_qa_reports_valid_status",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_research_qa_reports_ws_research",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "workflow_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_research_qa_reports_ws_workflow",
            ondelete="SET NULL",
        ),
        Index(
            "ix_research_qa_reports_ws_research_ver", "workspace_id", "research_id", "qa_version"
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    research_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    workflow_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    qa_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    rerun_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    qa_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    overall_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    dimension_scores: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    hard_failures: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    warnings: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    verified_claims: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    unsupported_claims: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    contradicted_claims: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    unverifiable_claims: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    numerical_discrepancies: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    missing_evidence: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    consistency_issues: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    policy_violations: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    completeness_issues: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    agent_level_results: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    evaluation_version: Mapped[str] = mapped_column(String(32), nullable=False)
    qa_latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    triggered_by_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), index=True
    )


class QualityGateOutcome(Base):
    """Per-gate threshold check result recorded during a Research QA evaluation."""

    __tablename__ = "quality_gate_outcomes"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_quality_gate_outcomes_ws_id"),
        CheckConstraint(
            "severity IN ('warning', 'blocking')",
            name="ck_quality_gate_outcomes_valid_severity",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "qa_id"],
            ["research_qa_reports.workspace_id", "research_qa_reports.id"],
            name="fk_quality_gate_outcomes_ws_qa",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_quality_gate_outcomes_ws_research",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    qa_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    research_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    gate_name: Mapped[str] = mapped_column(String(80), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(80), nullable=False)
    threshold_value: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    observed_value: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    is_blocking: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    research_category: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class ClaimVerificationRecord(Base):
    """Per-claim evidence, provenance, numerical, and source verification outcome."""

    __tablename__ = "claim_verifications"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_claim_verifications_ws_id"),
        CheckConstraint(
            "verification_status IN ('VERIFIED', 'PARTIALLY_VERIFIED', 'UNSUPPORTED', "
            "'CONTRADICTED', 'UNVERIFIABLE', 'NOT_APPLICABLE')",
            name="ck_claim_verifications_valid_status",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_claim_verifications_ws_research",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "qa_report_id"],
            ["research_qa_reports.workspace_id", "research_qa_reports.id"],
            name="fk_claim_verifications_ws_qa",
            ondelete="SET NULL",
        ),
        Index("ix_claim_verifications_ws_research", "workspace_id", "research_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    research_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    qa_report_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    agent_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    agent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    claim_id: Mapped[str] = mapped_column(String(120), nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    claim_type: Mapped[str] = mapped_column(String(48), nullable=False)
    claim_category: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)
    metric_reference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    period: Mapped[str | None] = mapped_column(String(64), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    evidence_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    calculation_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    numerical_comparison: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    discrepancy_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_method: Mapped[str] = mapped_column(String(64), nullable=False)
    verifier_version: Mapped[str] = mapped_column(String(32), nullable=False)
    remaining_uncertainty: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), index=True
    )


class EvaluationDataset(Base):
    """Curated, version-controlled benchmark dataset registry."""

    __tablename__ = "evaluation_datasets"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    dataset_key: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    agent_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    research_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class EvaluationDatasetVersion(Base):
    """Immutable version snapshot of benchmark test cases for reproducible runs."""

    __tablename__ = "evaluation_dataset_versions"
    __table_args__ = (
        UniqueConstraint("dataset_id", "dataset_version", name="uq_eval_dataset_id_ver"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("evaluation_datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_version: Mapped[str] = mapped_column(String(32), nullable=False)
    case_count: Mapped[int] = mapped_column(Integer, nullable=False)
    cases_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class EvaluationRun(Base):
    """Workspace-scoped evaluation run record storing configuration and aggregate metrics."""

    __tablename__ = "evaluation_runs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_evaluation_runs_ws_id"),
        CheckConstraint(
            "evaluation_mode IN ('unit', 'agent', 'workflow', 'regression', "
            "'adversarial', 'dataset_comparison', 'version_comparison')",
            name="ck_evaluation_runs_valid_mode",
        ),
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed')",
            name="ck_evaluation_runs_valid_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("evaluation_datasets.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    dataset_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    dataset_version: Mapped[str] = mapped_column(String(32), nullable=False)
    evaluation_mode: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    target_agent_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    agent_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    model_provider: Mapped[str | None] = mapped_column(String(48), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    guardrail_policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    evaluation_code_version: Mapped[str] = mapped_column(String(32), nullable=False)
    execution_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    total_cases: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    passed_cases: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    failed_cases: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    hard_failure_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    dimension_summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    triggered_by_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), index=True
    )


class EvaluationCaseResult(Base):
    """Per-case evaluation outcome linked to an EvaluationRun."""

    __tablename__ = "evaluation_case_results"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_eval_case_results_ws_id"),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["evaluation_runs.workspace_id", "evaluation_runs.id"],
            name="fk_eval_case_results_ws_run",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    case_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    agent_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    research_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    difficulty: Mapped[str] = mapped_column(String(24), nullable=False)
    tags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    hard_failure: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    dimension_scores: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    hard_failure_reasons: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    warnings: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class RegressionComparison(Base):
    """Cross-version evaluation run comparison detecting quality/policy regressions."""

    __tablename__ = "regression_comparisons"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_regression_comparisons_ws_id"),
        CheckConstraint(
            "severity IN ('none', 'warning', 'critical')",
            name="ck_regression_comparisons_valid_severity",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "baseline_run_id"],
            ["evaluation_runs.workspace_id", "evaluation_runs.id"],
            name="fk_regression_comparisons_ws_baseline",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "candidate_run_id"],
            ["evaluation_runs.workspace_id", "evaluation_runs.id"],
            name="fk_regression_comparisons_ws_candidate",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    baseline_run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    candidate_run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    regression_detected: Mapped[bool] = mapped_column(Boolean, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    metric_deltas: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    regressions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    improvements: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), index=True
    )


class QualityFeedbackRecord(Base):
    """Auditable feedback signal stored without auto-modifying production models or prompts."""

    __tablename__ = "quality_feedback"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_quality_feedback_ws_id"),
        CheckConstraint(
            "feedback_category IN ('incorrect_finding', 'missing_evidence', "
            "'misleading_interpretation', 'incorrect_calculation', "
            "'incomplete_research', 'false_risk_identification', 'incorrect_synthesis', "
            "'missing_research_area', 'incorrect_risk_assessment', 'incomplete_report', 'other')",
            name="ck_quality_feedback_valid_category",
        ),
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_quality_feedback_valid_severity",
        ),
        CheckConstraint(
            "review_status IN ('recorded', 'triaged', 'validated', 'rejected')",
            name="ck_quality_feedback_valid_review_status",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_quality_feedback_ws_research",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    research_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    report_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True, index=True)
    agent_output_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    agent_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    claim_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    feedback_category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_correction: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    review_status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'recorded'")
    )
    submitted_by_user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), index=True
    )
