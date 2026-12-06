"""Output guardrail validator orchestrating schema, evidence, safety, and disclosures."""

from datetime import UTC, datetime

from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailStage,
)
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.contracts import GuardrailEvaluationResult, PolicyRuleViolation
from app.guardrails.policies.disclosure_policy import evaluate_disclosure_policy
from app.guardrails.policies.evidence_policy import evaluate_evidence_policy
from app.guardrails.policies.financial_policy import evaluate_financial_and_confidence_policy
from app.guardrails.policies.safety_policy import evaluate_output_safety_policy
from app.guardrails.validators.claim_validator import validate_output_claims
from app.guardrails.validators.schema_validator import validate_agent_output_schema
from app.schemas.orchestration import AgentOutput


def validate_agent_output(
    output: AgentOutput,
    context: GuardrailContext,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> GuardrailEvaluationResult:
    """Evaluate all output guardrails across schema, provenance, math, safety, & disclosure."""
    findings: list[PolicyRuleViolation] = []
    findings.extend(validate_agent_output_schema(output, policy_version=policy_version))
    findings.extend(evaluate_evidence_policy(output, context, policy_version=policy_version))
    findings.extend(evaluate_financial_and_confidence_policy(output, policy_version=policy_version))
    findings.extend(evaluate_output_safety_policy(output, policy_version=policy_version))
    findings.extend(evaluate_disclosure_policy(output, policy_version=policy_version))
    findings.extend(validate_output_claims(output, policy_version=policy_version))

    blocking = [v for v in findings if v.decision == GuardrailDecision.BLOCK]
    warnings = [v for v in findings if v.decision == GuardrailDecision.WARN]
    decision = (
        GuardrailDecision.BLOCK
        if blocking
        else GuardrailDecision.WARN
        if warnings
        else GuardrailDecision.ALLOW
    )

    return GuardrailEvaluationResult(
        stage=GuardrailStage.OUTPUT,
        decision=decision,
        allowed=not blocking,
        policy_version=policy_version,
        violations=findings,
        warnings=warnings,
        evaluated_at=datetime.now(tz=UTC),
    )
