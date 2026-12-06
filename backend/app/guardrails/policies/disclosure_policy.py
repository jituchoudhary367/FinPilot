"""Policy 5: Transparency, explicit assumptions, limitations, and non-advisory disclosure."""

from app.core.orchestration_types import AgentType
from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailSeverity,
    GuardrailStage,
    PolicyCategory,
)
from app.guardrails.core.contracts import PolicyRuleViolation
from app.schemas.orchestration import AgentOutput

_POLICY_ID = "POL-TRANSPARENCY-DISCLOSURE"


def evaluate_disclosure_policy(
    output: AgentOutput,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[PolicyRuleViolation]:
    """Ensure explicit disclosures of assumptions, limitations, and committee disclaimers."""
    violations: list[PolicyRuleViolation] = []
    agent_str = str(output.agent_type)

    if (
        not output.evidence_refs
        and not output.calculation_refs
        and not output.limitations
        and not output.unresolved_questions
    ):
        violations.append(
            PolicyRuleViolation(
                policy_id=_POLICY_ID,
                policy_version=policy_version,
                rule_code="MISSING_DATA_GAP_DISCLOSURE",
                category=PolicyCategory.TRANSPARENCY_DISCLOSURE,
                stage=GuardrailStage.OUTPUT,
                severity=GuardrailSeverity.WARNING,
                decision=GuardrailDecision.WARN,
                agent_type=agent_str,
                message=(
                    "Output has no evidence/calculation refs and omits explicit limitations or "
                    "unresolved_questions."
                ),
            )
        )

    if str(output.agent_type) == str(AgentType.INVESTMENT_COMMITTEE):
        domain = output.domain_analysis or {}
        overall = domain.get("overall_assessment") or {}
        if overall.get("is_investment_advice") is True:
            violations.append(
                PolicyRuleViolation(
                    policy_id=_POLICY_ID,
                    policy_version=policy_version,
                    rule_code="COMMITTEE_MUST_NOT_CLAIM_INVESTMENT_ADVICE",
                    category=PolicyCategory.ADVICE_TRADING_BOUNDARIES,
                    stage=GuardrailStage.OUTPUT,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    agent_type=agent_str,
                    message=(
                        "Investment Committee synthesis flagged is_investment_advice=True, "
                        "violating non-advisory policy."
                    ),
                )
            )
        if not overall.get("disclaimer"):
            violations.append(
                PolicyRuleViolation(
                    policy_id=_POLICY_ID,
                    policy_version=policy_version,
                    rule_code="MISSING_COMMITTEE_DISCLAIMER",
                    category=PolicyCategory.TRANSPARENCY_DISCLOSURE,
                    stage=GuardrailStage.OUTPUT,
                    severity=GuardrailSeverity.WARNING,
                    decision=GuardrailDecision.WARN,
                    agent_type=agent_str,
                    message="Investment Committee output is missing non-advisory disclaimer text.",
                )
            )

    return violations
