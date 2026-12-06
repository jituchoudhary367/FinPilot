"""Research Quality Assurance engine, configurable quality gates, and remediation."""

from app.qa.contracts import QualityGateResult, QualityGateSpec, ResearchQAEvaluation
from app.qa.engine import ResearchQAEngine
from app.qa.gates import DEFAULT_QUALITY_GATES, evaluate_quality_gates
from app.qa.remediation import MAX_QA_RERUNS, RemediationDecision, determine_remediation_action

__all__ = [
    "DEFAULT_QUALITY_GATES",
    "MAX_QA_RERUNS",
    "QualityGateResult",
    "QualityGateSpec",
    "RemediationDecision",
    "ResearchQAEvaluation",
    "ResearchQAEngine",
    "determine_remediation_action",
    "evaluate_quality_gates",
]
