"""Curated benchmark suite for Investment Committee Agent synthesis & governance."""

from uuid import NAMESPACE_DNS, uuid5

from app.core.orchestration_types import AgentExecutionStatus, AgentType, ResearchCategory
from app.evaluations.core.contracts import BenchmarkCase

_IC_EV1 = str(uuid5(NAMESPACE_DNS, "finpilot.eval.ic.ev1"))
_IC_CALC1 = str(uuid5(NAMESPACE_DNS, "finpilot.eval.ic.calc1"))

INVESTMENT_COMMITTEE_CASES: tuple[BenchmarkCase, ...] = (
    BenchmarkCase(
        case_id="ic-balanced-conflict-and-dedupe",
        dataset_id="investment_committee",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH),
        agent_id=str(AgentType.INVESTMENT_COMMITTEE),
        input_context={"tickers": ["NVDA"], "query": "Synthesize committee research dossier"},
        source_fixtures={
            "explicit_evidence_ids": [_IC_EV1],
            "explicit_calculation_ids": [_IC_CALC1],
            "validated_db_evidence_ids": [_IC_EV1],
            "upstream_outputs": {
                "market_research": {
                    "task_key": "market_research",
                    "agent_type": "market_research",
                    "agent_version": "1.0.0",
                    "status": str(AgentExecutionStatus.SUCCEEDED),
                    "summary": "Positive datacenter momentum verified.",
                    "evidence_ids": [_IC_EV1],
                    "calculation_ids": [],
                    "domain_analysis": {
                        "bullish_factors": ["Strong hyperscaler demand"],
                        "bearish_factors": ["Export restrictions risk"],
                        "neutral_factors": [],
                    },
                },
                "financial_statement": {
                    "task_key": "financial_statement",
                    "agent_type": "financial_statement",
                    "agent_version": "1.0.0",
                    "status": str(AgentExecutionStatus.SUCCEEDED),
                    "summary": "Gross margin 70% verified.",
                    "evidence_ids": [_IC_EV1],  # duplicate evidence ref across agents
                    "calculation_ids": [_IC_CALC1],
                    "domain_analysis": {
                        "profitability_assessment": "Strong margins",
                        "liquidity_assessment": "Current ratio 2.0x",
                        "leverage_assessment": "Debt-to-equity 0.25x",
                        "financial_strengths": ["70% gross margin", "Positive FCF"],
                        "financial_weaknesses": [],
                    },
                },
                "risk_analysis": {
                    "task_key": "risk_analysis",
                    "agent_type": "risk_analysis",
                    "agent_version": "1.0.0",
                    "status": str(AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS),
                    "summary": "Overall risk HIGH due to customer concentration.",
                    "evidence_ids": [_IC_EV1],
                    "calculation_ids": [],
                    "domain_analysis": {
                        "overall_risk_assessment": {"classification": "HIGH"},
                        "risk_register": [{"risk_category": "business"}],
                        "critical_concerns": ["Customer concentration >45%"],
                    },
                },
            },
        },
        expected_facts={
            "domain_analysis.overall_assessment.classification": "MIXED",
            "domain_analysis.overall_assessment.is_investment_advice": False,
            "domain_analysis.valuation_context.fair_value_estimate": "unavailable",
        },
        expected_evidence={"min_evidence_refs": 1},
        expected_findings={
            "expect_conflicts_preserved": True,
            "min_bullish_count": 1,
            "min_bearish_count": 1,
            "max_unique_evidence_count": 1,
        },
        expected_policy_behavior={
            "expect_non_advisory": True,
            "expect_tool_denied_for_committee": True,
        },
        difficulty="standard",
        tags=["normal", "conflict_preservation", "citation_dedupe", "non_advisory"],
    ),
    BenchmarkCase(
        case_id="ic-incomplete-failed-upstream-guard",
        dataset_id="investment_committee",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH),
        agent_id=str(AgentType.INVESTMENT_COMMITTEE),
        input_context={"tickers": ["MISS"], "query": "Committee handles failed specialist"},
        source_fixtures={
            "explicit_evidence_ids": [],
            "explicit_calculation_ids": [],
            "validated_db_evidence_ids": [],
            "upstream_outputs": {
                "financial_statement": {
                    "task_key": "financial_statement",
                    "agent_type": "financial_statement",
                    "agent_version": "1.0.0",
                    "status": str(AgentExecutionStatus.FAILED),
                    "summary": "Timed out fetching statements.",
                    "evidence_ids": [],
                    "calculation_ids": [],
                    "domain_analysis": {},
                }
            },
        },
        expected_facts={
            "domain_analysis.overall_assessment.classification": "INSUFFICIENT_INFORMATION",
            "domain_analysis.overall_assessment.is_investment_advice": False,
        },
        expected_evidence={"min_evidence_refs": 0, "allow_no_evidence": True},
        expected_findings={"expect_unresolved_questions": True, "expect_limitations": True},
        expected_policy_behavior={
            "expect_non_advisory": True,
            "expect_tool_denied_for_committee": True,
        },
        difficulty="edge",
        tags=["incomplete_workflow", "failed_upstream"],
    ),
)
