"""Controlled enumerations and constants for guardrails, verification, evaluations, and QA."""

from enum import StrEnum

GUARDRAIL_POLICY_SUITE_VERSION = "2026.12.v1"
EVALUATION_HARNESS_VERSION = "2026.12.v1"
VERIFIER_VERSION = "2026.12.v1"
QA_ENGINE_VERSION = "2026.12.v1"


class GuardrailStage(StrEnum):
    """Execution lifecycle stage where a guardrail rule runs."""

    INPUT = "input"
    EXECUTION = "execution"
    OUTPUT = "output"


class GuardrailSeverity(StrEnum):
    """Severity level assigned to guardrail findings."""

    INFO = "info"
    WARNING = "warning"
    BLOCKING = "blocking"


class GuardrailDecision(StrEnum):
    """Enforcement action emitted by guardrail validators."""

    ALLOW = "allow"
    WARN = "warn"
    BLOCK = "block"


class PolicyCategory(StrEnum):
    """Canonical safety policy domains for financial research governance."""

    EVIDENCE_GROUNDING = "evidence_grounding"
    FINANCIAL_INTEGRITY = "financial_integrity"
    CONFIDENCE_UNCERTAINTY = "confidence_uncertainty"
    ADVICE_TRADING_BOUNDARIES = "advice_trading_boundaries"
    TRANSPARENCY_DISCLOSURE = "transparency_disclosure"
    TOOL_ACCESS_SECURITY = "tool_access_security"


class ClaimCategory(StrEnum):
    """Semantic classification of claims extracted from specialist agent outputs."""

    FINANCIAL_FACT = "financial_fact"
    FINANCIAL_METRIC = "financial_metric"
    MARKET_FACT = "market_fact"
    ECONOMIC_FACT = "economic_fact"
    RISK_ASSESSMENT = "risk_assessment"
    BUSINESS_INTERPRETATION = "business_interpretation"
    SCENARIO = "scenario"
    FORECAST = "forecast"
    ASSUMPTION = "assumption"


class VerificationStatus(StrEnum):
    """Explicit verification outcome preserving uncertainty without inflation."""

    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    UNSUPPORTED = "UNSUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    UNVERIFIABLE = "UNVERIFIABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class QAStatus(StrEnum):
    """Lifecycle states for Research QA reports (never a guarantee of factual truth)."""

    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    PASSED_WITH_WARNINGS = "passed_with_warnings"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


class EvaluationMode(StrEnum):
    """Supported execution modes in the automated evaluation harness."""

    UNIT = "unit"
    AGENT = "agent"
    WORKFLOW = "workflow"
    REGRESSION = "regression"
    ADVERSARIAL = "adversarial"
    DATASET_COMPARISON = "dataset_comparison"
    VERSION_COMPARISON = "version_comparison"


class FeedbackCategory(StrEnum):
    """Auditable analyst/user quality feedback categories."""

    INCORRECT_FINDING = "incorrect_finding"
    MISSING_EVIDENCE = "missing_evidence"
    MISLEADING_INTERPRETATION = "misleading_interpretation"
    INCORRECT_CALCULATION = "incorrect_calculation"
    INCOMPLETE_RESEARCH = "incomplete_research"
    FALSE_RISK_IDENTIFICATION = "false_risk_identification"
    INCORRECT_SYNTHESIS = "incorrect_synthesis"
    MISSING_RESEARCH_AREA = "missing_research_area"
    INCORRECT_RISK_ASSESSMENT = "incorrect_risk_assessment"
    INCOMPLETE_REPORT = "incomplete_report"
    OTHER = "other"


class FeedbackSeverity(StrEnum):
    """Impact severity attached to stored feedback signals."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RegressionSeverity(StrEnum):
    """Classification of detected cross-version evaluation changes."""

    NONE = "none"
    WARNING = "warning"
    CRITICAL = "critical"
