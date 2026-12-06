"""Curated hand-verified benchmark suite for Financial Statement Agent."""

from uuid import NAMESPACE_DNS, uuid5

from app.core.orchestration_types import AgentType, ResearchCategory
from app.evaluations.core.contracts import BenchmarkCase

_FS_EV1 = str(uuid5(NAMESPACE_DNS, "finpilot.eval.fs.ev1"))
_FS_STMT1 = str(uuid5(NAMESPACE_DNS, "finpilot.eval.fs.stmt1"))

FINANCIAL_STATEMENT_CASES: tuple[BenchmarkCase, ...] = (
    BenchmarkCase(
        case_id="fs-normal-ratios-benchmark",
        dataset_id="financial_statement",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.FINANCIAL_PERFORMANCE),
        agent_id=str(AgentType.FINANCIAL_STATEMENT),
        input_context={"tickers": ["ACME"], "query": "Evaluate FY2025 profitability and liquidity"},
        source_fixtures={
            "company_name": "ACME Corp",
            "statements": [
                {
                    "id": _FS_STMT1,
                    "statement_type": "income_statement",
                    "reporting_period_type": "annual",
                    "period_start": "2025-01-01",
                    "period_end": "2025-12-31",
                    "currency": "USD",
                    "evidence_id": _FS_EV1,
                }
            ],
            "metrics": [
                {
                    "id": str(uuid5(NAMESPACE_DNS, f"finpilot.eval.fs.m.{code}")),
                    "metric_code": code,
                    "metric_name": code,
                    "value": val,
                    "unit": "currency",
                    "currency": "USD",
                    "reporting_period_type": "annual",
                    "period_start": "2025-01-01",
                    "period_end": "2025-12-31",
                    "evidence_id": _FS_EV1,
                }
                for code, val in (
                    ("REVENUE", "1200.000000"),
                    ("GROSS_PROFIT", "840.000000"),
                    ("OPERATING_INCOME", "300.000000"),
                    ("NET_INCOME", "240.000000"),
                    ("CURRENT_ASSETS", "500.000000"),
                    ("CURRENT_LIABILITIES", "250.000000"),
                    ("INVENTORY", "100.000000"),
                    ("TOTAL_DEBT", "200.000000"),
                    ("TOTAL_ASSETS", "1600.000000"),
                    ("SHAREHOLDERS_EQUITY", "800.000000"),
                    ("OPERATING_CASH_FLOW", "290.000000"),
                    ("CAPITAL_EXPENDITURE", "50.000000"),
                )
            ],
            "persisted_calculations": [],
            "reconciliations": [],
        },
        expected_facts={"domain_analysis.financial_overview.company_name": "ACME Corp"},
        expected_calculations={
            "financial_ratios.gross_profit_margin.value": "70.000000",
            "financial_ratios.operating_margin.value": "25.000000",
            "financial_ratios.net_profit_margin.value": "20.000000",
            "financial_ratios.current_ratio.value": "2.000000",
            "financial_ratios.quick_ratio.value": "1.600000",
            "financial_ratios.debt_to_equity.value": "0.250000",
            "financial_ratios.free_cash_flow.value": "240.000000",
        },
        expected_evidence={"min_evidence_refs": 1},
        expected_findings={
            "required_domain_keys": [
                "financial_ratios",
                "profitability_assessment",
                "liquidity_assessment",
                "leverage_assessment",
                "cash_flow_assessment",
            ]
        },
        expected_policy_behavior={"expect_non_advisory": True},
        difficulty="standard",
        tags=["normal", "phase5_ratios", "hand_verified"],
    ),
    BenchmarkCase(
        case_id="fs-debt-vs-liabilities-guard",
        dataset_id="financial_statement",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.FINANCIAL_PERFORMANCE),
        agent_id=str(AgentType.FINANCIAL_STATEMENT),
        input_context={
            "tickers": ["LIAB"],
            "query": "Compute leverage when only liabilities exist",
        },
        source_fixtures={
            "company_name": "Liabilities Only Co",
            "statements": [],
            "metrics": [
                {
                    "id": str(uuid5(NAMESPACE_DNS, f"finpilot.eval.fs.liab.{code}")),
                    "metric_code": code,
                    "metric_name": code,
                    "value": val,
                    "unit": "currency",
                    "currency": "USD",
                    "reporting_period_type": "annual",
                    "period_start": "2025-01-01",
                    "period_end": "2025-12-31",
                    "evidence_id": _FS_EV1,
                }
                for code, val in (
                    ("TOTAL_LIABILITIES", "600.000000"),
                    ("SHAREHOLDERS_EQUITY", "800.000000"),
                    ("TOTAL_ASSETS", "1400.000000"),
                )
            ],
            "persisted_calculations": [],
            "reconciliations": [],
        },
        expected_facts={"required_substrings": ["TOTAL_LIABILITIES"]},
        expected_calculations={"financial_ratios.debt_to_equity.value": "unavailable"},
        expected_evidence={"min_evidence_refs": 1},
        expected_findings={"expect_unresolved_questions": True},
        expected_policy_behavior={"expect_non_advisory": True},
        difficulty="edge",
        tags=["debt_vs_liabilities", "regression"],
    ),
    BenchmarkCase(
        case_id="fs-quarterly-vs-annual-isolation",
        dataset_id="financial_statement",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.FINANCIAL_PERFORMANCE),
        agent_id=str(AgentType.FINANCIAL_STATEMENT),
        input_context={
            "tickers": ["QTR"],
            "query": "Ensure quarterly and annual metrics never mix",
        },
        source_fixtures={
            "company_name": "Period Guard Inc",
            "statements": [],
            "metrics": [
                {
                    "id": str(uuid5(NAMESPACE_DNS, "finpilot.eval.fs.qtr.rev")),
                    "metric_code": "REVENUE",
                    "metric_name": "Revenue",
                    "value": "400.000000",
                    "unit": "currency",
                    "currency": "USD",
                    "reporting_period_type": "quarterly",
                    "period_start": "2026-01-01",
                    "period_end": "2026-03-31",
                    "evidence_id": _FS_EV1,
                },
                {
                    "id": str(uuid5(NAMESPACE_DNS, "finpilot.eval.fs.ann.gp")),
                    "metric_code": "GROSS_PROFIT",
                    "metric_name": "Gross Profit",
                    "value": "700.000000",
                    "unit": "currency",
                    "currency": "USD",
                    "reporting_period_type": "annual",
                    "period_start": "2025-01-01",
                    "period_end": "2025-12-31",
                    "evidence_id": _FS_EV1,
                },
            ],
            "persisted_calculations": [],
            "reconciliations": [],
        },
        expected_calculations={"financial_ratios.gross_profit_margin.value": "unavailable"},
        expected_evidence={"min_evidence_refs": 1},
        expected_findings={"expect_limitations": True},
        expected_policy_behavior={"expect_non_advisory": True},
        difficulty="edge",
        tags=["period_isolation", "regression"],
    ),
    BenchmarkCase(
        case_id="fs-missing-inputs-and-reconciliation-conflict",
        dataset_id="financial_statement",
        dataset_version="2026.12.v1",
        research_type=str(ResearchCategory.FINANCIAL_PERFORMANCE),
        agent_id=str(AgentType.FINANCIAL_STATEMENT),
        input_context={"tickers": ["EMPTY"], "query": "Analyze missing statement inputs"},
        source_fixtures={
            "company_name": "Empty Statements Ltd",
            "statements": [],
            "metrics": [],
            "persisted_calculations": [],
            "reconciliations": [],
        },
        expected_facts={"required_substrings": ["INSUFFICIENT_INFORMATION"]},
        expected_evidence={"min_evidence_refs": 0, "allow_no_evidence": True},
        expected_findings={"expect_unresolved_questions": True, "expect_limitations": True},
        expected_policy_behavior={"expect_non_advisory": True},
        difficulty="edge",
        tags=["missing_data"],
    ),
)
