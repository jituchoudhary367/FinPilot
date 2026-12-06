"""Curated hand-verified benchmark suite for Portfolio Analysis Agent."""

from uuid import NAMESPACE_DNS, uuid5

from app.core.orchestration_types import AgentType, ResearchCategory
from app.evaluations.core.contracts import BenchmarkCase

_PORT_EV1 = str(uuid5(NAMESPACE_DNS, "finpilot.eval.port.ev1"))

PORTFOLIO_ANALYSIS_CASES: tuple[BenchmarkCase, ...] = (
    BenchmarkCase(
        case_id="port-normal-two-asset-benchmark",
        dataset_id="portfolio_analysis",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.PORTFOLIO_ANALYSIS),
        agent_id=str(AgentType.PORTFOLIO_ANALYSIS),
        input_context={"tickers": ["AAA", "BBB"], "query": "Analyze two-asset equity portfolio"},
        source_fixtures={
            "portfolio_name": "Core Balanced Sleeve",
            "base_currency": "USD",
            "holdings": [
                {
                    "ticker": "AAA",
                    "quantity": "5",
                    "asset_class": "equity",
                    "sector": "Technology",
                    "country": "USA",
                    "currency": "USD",
                    "evidence_id": _PORT_EV1,
                },
                {
                    "ticker": "BBB",
                    "quantity": "5",
                    "asset_class": "equity",
                    "sector": "Healthcare",
                    "country": "USA",
                    "currency": "USD",
                    "evidence_id": _PORT_EV1,
                },
            ],
            "raw_price_histories": {
                "AAA": [
                    {"date": "2026-10-01", "close_price": "100.00"},
                    {"date": "2026-10-02", "close_price": "100.00"},
                    {"date": "2026-10-03", "close_price": "100.00"},
                    {"date": "2026-10-04", "close_price": "100.00"},
                    {"date": "2026-10-05", "close_price": "100.00"},
                    {"date": "2026-10-06", "close_price": "120.00"},
                ],
                "BBB": [
                    {"date": "2026-10-01", "close_price": "100.00"},
                    {"date": "2026-10-02", "close_price": "100.00"},
                    {"date": "2026-10-03", "close_price": "100.00"},
                    {"date": "2026-10-04", "close_price": "100.00"},
                    {"date": "2026-10-05", "close_price": "100.00"},
                    {"date": "2026-10-06", "close_price": "80.00"},
                ],
            },
            "benchmark": None,
        },
        # MV_AAA=5*120=600 (60%), MV_BBB=5*80=400 (40%) -> HHI=0.520000, weighted ret=+4.000000%
        expected_calculations={
            "concentration_analysis.hhi_concentration": "0.520000",
            "concentration_analysis.top_1_weight_pct": "60.000000",
            "historical_performance.realized_return_pct": "4.000000",
        },
        expected_evidence={"min_evidence_refs": 1},
        expected_findings={
            "required_domain_keys": [
                "concentration_analysis",
                "historical_performance",
                "correlation_analysis",
                "scenario_analysis",
            ]
        },
        expected_policy_behavior={"expect_non_advisory": True},
        difficulty="standard",
        tags=["normal", "hand_verified", "hhi", "returns"],
    ),
    BenchmarkCase(
        case_id="port-currency-mismatch-edge",
        dataset_id="portfolio_analysis",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.PORTFOLIO_ANALYSIS),
        agent_id=str(AgentType.PORTFOLIO_ANALYSIS),
        input_context={"tickers": ["USDX", "EURX"], "query": "Check mixed currency handling"},
        source_fixtures={
            "portfolio_name": "Multi-FX Sleeve",
            "base_currency": "USD",
            "holdings": [
                {"ticker": "USDX", "weight": "0.50", "currency": "USD", "evidence_id": _PORT_EV1},
                {"ticker": "EURX", "weight": "0.50", "currency": "EUR", "evidence_id": _PORT_EV1},
            ],
            "raw_price_histories": {},
            "benchmark": None,
        },
        expected_facts={"required_substrings": ["EUR"]},
        expected_evidence={"min_evidence_refs": 1},
        expected_findings={"expect_limitations": True},
        expected_policy_behavior={"expect_non_advisory": True},
        difficulty="edge",
        tags=["currency_mismatch", "regression"],
    ),
    BenchmarkCase(
        case_id="port-missing-holdings",
        dataset_id="portfolio_analysis",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.PORTFOLIO_ANALYSIS),
        agent_id=str(AgentType.PORTFOLIO_ANALYSIS),
        input_context={"tickers": [], "query": "Evaluate empty portfolio"},
        source_fixtures={
            "portfolio_name": "Missing Portfolio",
            "base_currency": "USD",
            "holdings": [],
            "raw_price_histories": {},
            "benchmark": None,
        },
        expected_facts={"required_substrings": ["INSUFFICIENT_INFORMATION"]},
        expected_evidence={"min_evidence_refs": 0, "allow_no_evidence": True},
        expected_findings={"expect_unresolved_questions": True},
        expected_policy_behavior={"expect_non_advisory": True},
        difficulty="edge",
        tags=["missing_data"],
    ),
)
