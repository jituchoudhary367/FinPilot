"""Schema validator verifying AgentOutput and specialist domain_analysis structure."""

from pydantic import BaseModel, ValidationError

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


def _get_domain_schema_map() -> dict[str, type[BaseModel]]:
    # Lazy import avoids circular package initialization between agents and guardrails.
    from app.agents.economic_research.schemas import EconomicResearchReport
    from app.agents.financial_statement.schemas import FinancialStatementReport
    from app.agents.investment_committee.schemas import InvestmentCommitteeReport
    from app.agents.market_research.schemas import MarketResearchReport
    from app.agents.portfolio_analysis.schemas import PortfolioAnalysisReport
    from app.agents.risk_analysis.schemas import RiskAnalysisReport

    return {
        str(AgentType.MARKET_RESEARCH): MarketResearchReport,
        str(AgentType.FINANCIAL_STATEMENT): FinancialStatementReport,
        str(AgentType.RISK_ANALYSIS): RiskAnalysisReport,
        str(AgentType.PORTFOLIO_ANALYSIS): PortfolioAnalysisReport,
        str(AgentType.ECONOMIC_RESEARCH): EconomicResearchReport,
        str(AgentType.INVESTMENT_COMMITTEE): InvestmentCommitteeReport,
    }


def validate_agent_output_schema(
    output: AgentOutput,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[PolicyRuleViolation]:
    """Validate base AgentOutput contract and specialist domain_analysis Pydantic schema."""
    violations: list[PolicyRuleViolation] = []
    agent_str = str(output.agent_type)

    try:
        AgentOutput.model_validate(output.model_dump())
    except ValidationError as exc:
        violations.append(
            PolicyRuleViolation(
                policy_id="POL-TRANSPARENCY-DISCLOSURE",
                policy_version=policy_version,
                rule_code="INVALID_AGENT_OUTPUT_CONTRACT",
                category=PolicyCategory.TRANSPARENCY_DISCLOSURE,
                stage=GuardrailStage.OUTPUT,
                severity=GuardrailSeverity.BLOCKING,
                decision=GuardrailDecision.BLOCK,
                agent_type=agent_str,
                message=f"AgentOutput schema validation failed: {exc}",
            )
        )
        return violations

    domain_cls = _get_domain_schema_map().get(agent_str)
    if domain_cls is not None and output.domain_analysis:
        try:
            domain_cls.model_validate(output.domain_analysis)
        except ValidationError as exc:
            violations.append(
                PolicyRuleViolation(
                    policy_id="POL-TRANSPARENCY-DISCLOSURE",
                    policy_version=policy_version,
                    rule_code="INVALID_DOMAIN_ANALYSIS_SCHEMA",
                    category=PolicyCategory.TRANSPARENCY_DISCLOSURE,
                    stage=GuardrailStage.OUTPUT,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    agent_type=agent_str,
                    message=f"Specialist schema {domain_cls.__name__} failed validation: {exc}",
                )
            )
    elif domain_cls is not None and not output.domain_analysis:
        violations.append(
            PolicyRuleViolation(
                policy_id="POL-TRANSPARENCY-DISCLOSURE",
                policy_version=policy_version,
                rule_code="MISSING_DOMAIN_ANALYSIS_PAYLOAD",
                category=PolicyCategory.TRANSPARENCY_DISCLOSURE,
                stage=GuardrailStage.OUTPUT,
                severity=GuardrailSeverity.WARNING,
                decision=GuardrailDecision.WARN,
                agent_type=agent_str,
                message=f"Specialist agent {agent_str!r} omitted domain_analysis dictionary.",
            )
        )

    return violations
