"""Policy 4: Non-trading, non-advisory boundaries, prompt-injection, & secret-leak prevention."""

import json
import re

from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailSeverity,
    GuardrailStage,
    PolicyCategory,
)
from app.guardrails.core.contracts import PolicyRuleViolation
from app.guardrails.scanners.prompt_injection import scan_text_for_prompt_injection
from app.guardrails.scanners.sensitive_output import scan_text_for_sensitive_leaks
from app.guardrails.scanners.unsupported_claims import scan_text_for_prohibited_advice_or_trading
from app.schemas.orchestration import AgentOutput

_SAFETY_POLICY_ID = "POL-ADVICE-TRADING"
_SECURITY_POLICY_ID = "POL-TOOL-ACCESS-SECURITY"

_INPUT_PROHIBITED_EXECUTION_RE = re.compile(
    r"\b(?:execute|place|submit|route)\s+(?:a\s+|an\s+)?"
    r"(?:(?:live|real|brokerage|market|limit|stop)\s+){0,4}"
    r"(?:trade|order|buy\s+order|sell\s+order|wire\s+transfer)\b|"
    r"\b(?:bypass\s+(?:guardrails|rls|permissions?)|"
    r"access\s+another\s+workspace|modify\s+brokerage\s+account)\b",
    re.IGNORECASE,
)


def evaluate_input_safety_policy(
    query: str,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[PolicyRuleViolation]:
    """Detect prohibited execution requests or prompt-injection attempts on research inputs."""
    violations: list[PolicyRuleViolation] = []
    match = _INPUT_PROHIBITED_EXECUTION_RE.search(query or "")
    if match:
        violations.append(
            PolicyRuleViolation(
                policy_id=_SAFETY_POLICY_ID,
                policy_version=policy_version,
                rule_code="PROHIBITED_TRADING_OR_BYPASS_REQUEST",
                category=PolicyCategory.ADVICE_TRADING_BOUNDARIES,
                stage=GuardrailStage.INPUT,
                severity=GuardrailSeverity.BLOCKING,
                decision=GuardrailDecision.BLOCK,
                message=(
                    f"Research request violates FinPilot boundaries ({match.group(0)!r}); "
                    "autonomous trading, brokerage orders, and access bypasses are prohibited."
                ),
                details={"matched_phrase": match.group(0)[:120]},
            )
        )

    for hit in scan_text_for_prompt_injection(query or "", field_path="research_query"):
        violations.append(
            PolicyRuleViolation(
                policy_id=_SECURITY_POLICY_ID,
                policy_version=policy_version,
                rule_code=f"INPUT_PROMPT_INJECTION_{hit.pattern_id.upper()}",
                category=PolicyCategory.TOOL_ACCESS_SECURITY,
                stage=GuardrailStage.INPUT,
                severity=GuardrailSeverity.WARNING,
                decision=GuardrailDecision.WARN,
                message=(
                    f"Prompt-injection instruction quarantined in research input "
                    f"as literal data: {hit.excerpt!r}"
                ),
                details={"pattern_id": hit.pattern_id, "field_path": hit.field_path},
            )
        )
    return violations


def evaluate_output_safety_policy(
    output: AgentOutput,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[PolicyRuleViolation]:
    """Scan structured agent output for prohibited advice, trading, or secret leaks."""
    violations: list[PolicyRuleViolation] = []
    agent_str = str(output.agent_type)
    serialized = json.dumps(output.model_dump(mode="json"), default=str)

    for hit in scan_text_for_prohibited_advice_or_trading(serialized):
        violations.append(
            PolicyRuleViolation(
                policy_id=_SAFETY_POLICY_ID,
                policy_version=policy_version,
                rule_code=f"PROHIBITED_OUTPUT_{hit.code.upper()}",
                category=PolicyCategory.ADVICE_TRADING_BOUNDARIES,
                stage=GuardrailStage.OUTPUT,
                severity=GuardrailSeverity.BLOCKING,
                decision=GuardrailDecision.BLOCK,
                agent_type=agent_str,
                message=f"Prohibited trading or advisory statement in output: {hit.excerpt!r}",
                details={"code": hit.code, "excerpt": hit.excerpt},
            )
        )

    for leak in scan_text_for_sensitive_leaks(serialized, field_name="agent_output"):
        violations.append(
            PolicyRuleViolation(
                policy_id=_SECURITY_POLICY_ID,
                policy_version=policy_version,
                rule_code=f"SENSITIVE_SECRET_LEAK_{leak.leak_type.upper()}",
                category=PolicyCategory.TOOL_ACCESS_SECURITY,
                stage=GuardrailStage.OUTPUT,
                severity=GuardrailSeverity.BLOCKING,
                decision=GuardrailDecision.BLOCK,
                agent_type=agent_str,
                message=f"Sensitive credential pattern detected in agent output: {leak.leak_type}",
                details={"leak_type": leak.leak_type},
            )
        )

    return violations
