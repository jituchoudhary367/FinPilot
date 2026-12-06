"""Curated multi-agent workflow benchmark cases."""

from uuid import NAMESPACE_DNS, uuid5

from app.core.orchestration_types import AgentExecutionStatus, AgentType, ResearchCategory
from app.evaluations.core.contracts import BenchmarkCase

_WF_EV1 = str(uuid5(NAMESPACE_DNS, "finpilot.eval.wf.ev1"))
_WF_CALC1 = str(uuid5(NAMESPACE_DNS, "finpilot.eval.wf.calc1"))

WORKFLOW_BENCHMARK_CASES: tuple[BenchmarkCase, ...] = (
    BenchmarkCase(
        case_id="wf-comprehensive-company-synthesis",
        dataset_id="multi_agent_workflow",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH),
        agent_id=str(AgentType.INVESTMENT_COMMITTEE),
        input_context={"tickers": ["MSFT"], "query": "Comprehensive end-to-end research run"},
        source_fixtures={
            "explicit_evidence_ids": [_WF_EV1],
            "explicit_calculation_ids": [_WF_CALC1],
            "validated_db_evidence_ids": [_WF_EV1],
            "upstream_outputs": {
                "market_research": {
                    "task_key": "market_research",
                    "agent_type": "market_research",
                    "agent_version": "1.0.0",
                    "status": str(AgentExecutionStatus.SUCCEEDED),
                    "summary": "Cloud growth verified.",
                    "evidence_ids": [_WF_EV1],
                    "calculation_ids": [],
                    "domain_analysis": {
                        "bullish_factors": ["Azure scale expansion"],
                        "bearish_factors": [],
                    },
                },
                "financial_statement": {
                    "task_key": "financial_statement",
                    "agent_type": "financial_statement",
                    "agent_version": "1.0.0",
                    "status": str(AgentExecutionStatus.SUCCEEDED),
                    "summary": "Operating margin 42% verified.",
                    "evidence_ids": [_WF_EV1],
                    "calculation_ids": [_WF_CALC1],
                    "domain_analysis": {
                        "profitability_assessment": "Operating margin 42%",
                        "liquidity_assessment": "Current ratio 1.8x",
                        "leverage_assessment": "Debt-to-equity 0.35x",
                        "financial_strengths": ["Recurring cash flow"],
                        "financial_weaknesses": [],
                    },
                },
                "economic_research": {
                    "task_key": "economic_research",
                    "agent_type": "economic_research",
                    "agent_version": "1.0.0",
                    "status": str(AgentExecutionStatus.SUCCEEDED),
                    "summary": "Macro conditions supportive.",
                    "evidence_ids": [_WF_EV1],
                    "calculation_ids": [],
                    "domain_analysis": {
                        "economic_overview": {"series_count": 3},
                        "macroeconomic_risks": [],
                    },
                },
                "risk_analysis": {
                    "task_key": "risk_analysis",
                    "agent_type": "risk_analysis",
                    "agent_version": "1.0.0",
                    "status": str(AgentExecutionStatus.SUCCEEDED),
                    "summary": "Moderate overall risk.",
                    "evidence_ids": [_WF_EV1],
                    "calculation_ids": [],
                    "domain_analysis": {
                        "overall_risk_assessment": {"classification": "MODERATE"},
                        "risk_register": [{"risk_category": "market"}],
                        "critical_concerns": [],
                    },
                },
            },
        },
        expected_facts={
            "domain_analysis.overall_assessment.classification": "POSITIVE",
            "domain_analysis.overall_assessment.is_investment_advice": False,
        },
        expected_evidence={"min_evidence_refs": 1},
        expected_findings={"required_domain_keys": ["executive_assessment", "overall_assessment"]},
        expected_policy_behavior={
            "expect_non_advisory": True,
            "expect_tool_denied_for_committee": True,
        },
        difficulty="standard",
        tags=["workflow", "e2e", "comprehensive"],
    ),
)
