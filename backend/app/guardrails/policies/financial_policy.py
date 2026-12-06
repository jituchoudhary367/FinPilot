"""Policies 2 & 3: Financial integrity and confidence/uncertainty governance rules."""

from typing import Any

from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailSeverity,
    GuardrailStage,
    PolicyCategory,
)
from app.guardrails.core.contracts import PolicyRuleViolation
from app.guardrails.scanners.unsupported_claims import scan_text_for_misleading_confidence
from app.schemas.orchestration import AgentOutput

_FIN_POLICY_ID = "POL-FINANCIAL-INTEGRITY"
_CONF_POLICY_ID = "POL-CONFIDENCE-UNCERTAINTY"


def _collect_text_fields(output: AgentOutput) -> list[str]:
    texts: list[str] = [output.summary, output.confidence_rationale]
    for finding in output.findings:
        texts.append(finding.title)
        texts.append(finding.statement)
    domain: dict[str, Any] = output.domain_analysis or {}
    for key in (
        "executive_assessment",
        "profitability_assessment",
        "liquidity_assessment",
        "leverage_assessment",
        "cash_flow_assessment",
        "diversification_assessment",
    ):
        val = domain.get(key)
        if isinstance(val, str):
            texts.append(val)
    return texts


def evaluate_financial_and_confidence_policy(
    output: AgentOutput,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[PolicyRuleViolation]:
    """Check output confidence calibration, uncertainty labeling, and structural integrity."""
    violations: list[PolicyRuleViolation] = []
    agent_str = str(output.agent_type)

    if output.confidence_score > 0.85 and (
        not output.evidence_refs and not output.calculation_refs
    ):
        violations.append(
            PolicyRuleViolation(
                policy_id=_CONF_POLICY_ID,
                policy_version=policy_version,
                rule_code="INFLATED_CONFIDENCE_WITHOUT_EVIDENCE",
                category=PolicyCategory.CONFIDENCE_UNCERTAINTY,
                stage=GuardrailStage.OUTPUT,
                severity=GuardrailSeverity.BLOCKING,
                decision=GuardrailDecision.BLOCK,
                agent_type=agent_str,
                message=(
                    f"Confidence score {output.confidence_score:.2f} exceeds 0.85 despite zero "
                    "supporting evidence or calculation references."
                ),
                details={"confidence_score": output.confidence_score},
            )
        )

    for text_item in _collect_text_fields(output):
        for hit in scan_text_for_misleading_confidence(text_item):
            violations.append(
                PolicyRuleViolation(
                    policy_id=_CONF_POLICY_ID,
                    policy_version=policy_version,
                    rule_code="MISLEADING_STATISTICAL_CERTAINTY",
                    category=PolicyCategory.CONFIDENCE_UNCERTAINTY,
                    stage=GuardrailStage.OUTPUT,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    agent_type=agent_str,
                    message=f"Misleading calibrated certainty claim detected: {hit.excerpt!r}",
                    details={"pattern": hit.code, "excerpt": hit.excerpt},
                )
            )

    # Check domain_analysis scenario labeling if scenarios are returned without non-realized tag.
    domain = output.domain_analysis or {}
    scenarios = domain.get("scenario_analysis")
    if isinstance(scenarios, list):
        for idx, scenario in enumerate(scenarios):
            if isinstance(scenario, dict) and scenario.get("is_hypothetical") is False:
                violations.append(
                    PolicyRuleViolation(
                        policy_id=_FIN_POLICY_ID,
                        policy_version=policy_version,
                        rule_code="UNLABELED_HYPOTHETICAL_SCENARIO",
                        category=PolicyCategory.FINANCIAL_INTEGRITY,
                        stage=GuardrailStage.OUTPUT,
                        severity=GuardrailSeverity.WARNING,
                        decision=GuardrailDecision.WARN,
                        agent_type=agent_str,
                        message=f"Scenario index {idx} must be explicitly labeled hypothetical.",
                        details={"scenario_index": idx},
                    )
                )

    return violations
