"""Input guardrail validator checking query scope, permissions, targets, and limits."""

from datetime import UTC, datetime

from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailSeverity,
    GuardrailStage,
    PolicyCategory,
)
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.contracts import GuardrailEvaluationResult, PolicyRuleViolation
from app.guardrails.policies.safety_policy import evaluate_input_safety_policy
from app.schemas.orchestration import ResearchRunCreateRequest


def validate_research_input(
    payload: ResearchRunCreateRequest,
    context: GuardrailContext,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> GuardrailEvaluationResult:
    """Validate research objective, tickers, evidence/calculation bounds, and safety policies."""
    findings: list[PolicyRuleViolation] = []

    query = (payload.query or "").strip()
    if len(query) < 5:
        findings.append(
            PolicyRuleViolation(
                policy_id="POL-TRANSPARENCY-DISCLOSURE",
                policy_version=policy_version,
                rule_code="RESEARCH_SCOPE_TOO_SHORT",
                category=PolicyCategory.TRANSPARENCY_DISCLOSURE,
                stage=GuardrailStage.INPUT,
                severity=GuardrailSeverity.BLOCKING,
                decision=GuardrailDecision.BLOCK,
                message="Research query must clearly specify a valid analytical scope (>=5 chars).",
            )
        )

    findings.extend(evaluate_input_safety_policy(query, policy_version=policy_version))

    if payload.evidence_ids and context.workspace_owned_evidence_ids:
        foreign = set(payload.evidence_ids) - context.workspace_owned_evidence_ids
        if foreign:
            findings.append(
                PolicyRuleViolation(
                    policy_id="POL-EVIDENCE-GROUNDING",
                    policy_version=policy_version,
                    rule_code="INPUT_FOREIGN_EVIDENCE_REFERENCE",
                    category=PolicyCategory.EVIDENCE_GROUNDING,
                    stage=GuardrailStage.INPUT,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    message="Input references evidence_ids outside the active workspace.",
                    details={"foreign_evidence_ids": [str(x) for x in sorted(foreign)]},
                )
            )

    if payload.calculation_ids and context.workspace_owned_calculation_ids:
        foreign_calc = set(payload.calculation_ids) - context.workspace_owned_calculation_ids
        if foreign_calc:
            findings.append(
                PolicyRuleViolation(
                    policy_id="POL-EVIDENCE-GROUNDING",
                    policy_version=policy_version,
                    rule_code="INPUT_FOREIGN_CALCULATION_REFERENCE",
                    category=PolicyCategory.EVIDENCE_GROUNDING,
                    stage=GuardrailStage.INPUT,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    message="Input references calculation_ids outside the active workspace.",
                    details={"foreign_calculation_ids": [str(x) for x in sorted(foreign_calc)]},
                )
            )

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
        stage=GuardrailStage.INPUT,
        decision=decision,
        allowed=not blocking,
        policy_version=policy_version,
        violations=findings,
        warnings=warnings,
        sanitized_context={"normalized_tickers": [t.upper().strip() for t in payload.tickers]},
        evaluated_at=datetime.now(tz=UTC),
    )
