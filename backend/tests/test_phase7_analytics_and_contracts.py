"""Phase 7 domain benchmark, contract, and security unit tests for all six agents."""

from decimal import Decimal
from uuid import uuid4

from app.agents.economic_research.analysis import analyze_economic_environment
from app.agents.financial_statement.analysis import analyze_financial_statements
from app.agents.investment_committee.schemas import CommitteeClassification
from app.agents.investment_committee.synthesis import synthesize_committee_assessment
from app.agents.market_research.analysis import analyze_market_research
from app.agents.portfolio_analysis.analysis import analyze_portfolio
from app.agents.registry import build_default_agent_registry
from app.agents.risk_analysis.analysis import analyze_risks
from app.agents.risk_analysis.schemas import RiskSeverity
from app.agents.runtime import AgentRuntime
from app.agents.shared.findings import ClaimType, build_finding
from app.core.orchestration_types import (
    AgentExecutionStatus,
    AgentType,
    ResearchCategory,
)
from app.schemas.orchestration import (
    AgentInput,
    ResearchContext,
    UpstreamOutputSummary,
)


def test_phase7_registry_and_finding_provenance_downgrade() -> None:
    registry = build_default_agent_registry()
    assert registry.get(AgentType.MARKET_RESEARCH).__class__.__name__ == "MarketResearchAgent"
    assert (
        registry.get(AgentType.FINANCIAL_STATEMENT).__class__.__name__ == "FinancialStatementAgent"
    )
    assert registry.get(AgentType.RISK_ANALYSIS).__class__.__name__ == "RiskAnalysisAgent"
    assert registry.get(AgentType.PORTFOLIO_ANALYSIS).__class__.__name__ == "PortfolioAnalysisAgent"
    assert registry.get(AgentType.ECONOMIC_RESEARCH).__class__.__name__ == "EconomicResearchAgent"
    ic = registry.get(AgentType.INVESTMENT_COMMITTEE)
    assert ic.__class__.__name__ == "InvestmentCommitteeAgent"
    assert ic.spec.is_restricted_external_tools is True

    # Observed fact with NO evidence_refs must be downgraded cleanly to unverified_claim.
    unverified = build_finding(
        research_id=uuid4(),
        agent_id="market_research:1.0.0",
        finding_category="test",
        title="Unsupported claim",
        claim="Company holds 80% market share.",
        claim_type=ClaimType.OBSERVED_FACT,
        confidence=0.9,
        evidence_refs=[],
    )
    assert unverified.claim_type == ClaimType.UNVERIFIED_CLAIM
    assert unverified.confidence <= 0.35


def test_financial_statement_benchmark_period_isolation_and_debt_distinction() -> None:
    """Hand-verified financial ratio benchmark plus liability-vs-debt and restatement rules."""
    ev_id = str(uuid4())
    metrics = [
        # FY 2024 Annual
        {
            "id": str(uuid4()),
            "metric_code": "REVENUE",
            "value": "1000",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "GROSS_PROFIT",
            "value": "600",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "OPERATING_INCOME",
            "value": "250",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "NET_INCOME",
            "value": "180",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "TOTAL_ASSETS",
            "value": "2200",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "CURRENT_ASSETS",
            "value": "400",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "CURRENT_LIABILITIES",
            "value": "200",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "INVENTORY",
            "value": "50",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "PREPAID_EXPENSES",
            "value": "30",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "TOTAL_DEBT",
            "value": "300",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "SHAREHOLDERS_EQUITY",
            "value": "600",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "OPERATING_CASH_FLOW",
            "value": "270",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "CAPITAL_EXPENDITURE",
            "value": "70",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        # FY 2023 Annual for growth & average balance denominators
        {
            "id": str(uuid4()),
            "metric_code": "REVENUE",
            "value": "800",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2023-01-01",
            "period_end": "2023-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "OPERATING_INCOME",
            "value": "160",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2023-01-01",
            "period_end": "2023-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "TOTAL_ASSETS",
            "value": "1800",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2023-01-01",
            "period_end": "2023-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        {
            "id": str(uuid4()),
            "metric_code": "SHAREHOLDERS_EQUITY",
            "value": "500",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2023-01-01",
            "period_end": "2023-12-31",
            "reporting_period_type": "annual",
            "evidence_id": ev_id,
        },
        # Stray Q1 2025 quarterly record must NOT be mixed into annual growth comparison.
        {
            "id": str(uuid4()),
            "metric_code": "REVENUE",
            "value": "300",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2025-01-01",
            "period_end": "2025-03-31",
            "reporting_period_type": "quarterly",
            "evidence_id": ev_id,
        },
    ]
    reconciliations = [
        {
            "metric_code": "REVENUE",
            "period_key": "FY2023",
            "conflict_status": "restated",
            "rationale": "10-K/A adjusted prior year revenue recognition schedule.",
        }
    ]

    report, _warnings = analyze_financial_statements(
        company_name="Benchmark Corp",
        statements=[],
        metrics=metrics,
        persisted_calculations=[],
        reconciliations=reconciliations,
    )
    by_name = {r.metric_name: r for r in report.financial_ratios}
    assert Decimal(by_name["gross_profit_margin"].value) == Decimal("60.000000")
    assert Decimal(by_name["operating_margin"].value) == Decimal("25.000000")
    assert Decimal(by_name["net_profit_margin"].value) == Decimal("18.000000")
    assert Decimal(by_name["current_ratio"].value) == Decimal("2.000000")
    assert Decimal(by_name["quick_ratio"].value) == Decimal("1.600000")
    assert Decimal(by_name["debt_to_equity"].value) == Decimal("0.500000")
    assert Decimal(by_name["free_cash_flow"].value) == Decimal("200.000000")
    # Average Total Assets = (1800 + 2200) / 2 = 2000 -> ROA = 180/2000*100 = 9.0%
    assert Decimal(by_name["return_on_assets"].value) == Decimal("9.000000")
    # Annual YoY Revenue Growth = (1000 - 800)/800 * 100 = 25.0%, NOT mixed with Q1 2025 (300)
    assert Decimal(report.historical_trends["revenue_growth_pct"]) == Decimal("25.000000")
    assert report.cash_flow_analysis["cash_conversion_ratio"] == "1.500000"
    assert any("restated" in obs.lower() for obs in report.earnings_quality_observations)

    # Verify TOTAL_LIABILITIES without TOTAL_DEBT does NOT fabricate debt_to_equity.
    liab_only = [
        {
            "metric_code": "TOTAL_LIABILITIES",
            "value": "900",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
        },
        {
            "metric_code": "SHAREHOLDERS_EQUITY",
            "value": "600",
            "unit": "currency",
            "currency": "USD",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "reporting_period_type": "annual",
        },
    ]
    report_no_debt, _ = analyze_financial_statements(
        company_name="NoDebtSplit Inc",
        statements=[],
        metrics=liab_only,
        persisted_calculations=[],
        reconciliations=[],
    )
    no_debt_dte = next(
        r for r in report_no_debt.financial_ratios if r.metric_name == "debt_to_equity"
    )
    assert no_debt_dte.status == "unavailable"
    assert no_debt_dte.value is None
    assert any("TOTAL_DEBT" in lim for lim in report_no_debt.limitations)


def test_market_research_stale_conflicting_and_series_analytics() -> None:
    price_bars = [
        {"date": "2026-01-02", "close_price": "100.00"},
        {"date": "2026-01-03", "close_price": "110.00"},
        {"date": "2026-01-04", "close_price": "99.00"},
        {"date": "2026-01-05", "close_price": "105.00"},
        {"date": "2026-01-06", "close_price": "115.00"},
        {"date": "2026-01-07", "close_price": "120.00"},
    ]
    disclosures = [
        {
            "title": "New cloud contract",
            "summary": "Cloud unit signed multi-year enterprise deal.",
            "publication_date": "2026-11-20",
            "provider_code": "SEC_EDGAR",
            "sentiment": "bullish",
            "is_growth_driver": True,
        },
        {
            "title": "Old supply warning",
            "summary": "Component bottleneck disclosed in prior cycle.",
            "publication_date": "2024-01-10",
            "provider_code": "NEWS",
            "sentiment": "bearish",
            "is_risk": True,
        },
    ]
    report, _ = analyze_market_research(
        company_info={"name": "TechCorp", "sector": "TECH", "industry": "SOFTWARE"},
        securities=[],
        price_bars=price_bars,
        disclosures=disclosures,
        competitors=[],
        mcp_tool_payloads=[],
    )
    stats = report.market_positioning["price_analytics"]
    assert Decimal(stats["total_return_pct"]) == Decimal("20.000000")
    assert Decimal(stats["max_drawdown_pct"]) == Decimal("-10.000000")
    assert stats["annualized_volatility_pct"] is not None
    assert any("stale" in b.lower() for b in report.bearish_factors)
    assert any("Conflicting market disclosures" in n for n in report.neutral_factors)
    assert any("competitor" in q.lower() for q in report.unresolved_questions)


def test_risk_analysis_rules_insufficient_info_and_sensitivity() -> None:
    # Missing data -> INSUFFICIENT_INFORMATION rather than fabricated score.
    empty_risk, _ = analyze_risks(
        financial_domain=None,
        market_domain=None,
        economic_domain=None,
        portfolio_domain=None,
        risk_disclosures=[],
        evidence_ids=[],
        calculation_ids=[],
    )
    assert (
        empty_risk.overall_risk_assessment["classification"]
        == RiskSeverity.INSUFFICIENT_INFORMATION
    )
    assert empty_risk.overall_risk_assessment["rule_score_1_to_4"] is None

    # Quantitative elevated leverage + negative FCF + volatile market + conflicting bullish factor.
    fin_dom = {
        "financial_ratios": [
            {"metric_name": "current_ratio", "status": "valid", "value": "0.80"},
            {"metric_name": "debt_to_equity", "status": "valid", "value": "3.10"},
            {"metric_name": "free_cash_flow", "status": "valid", "value": "-50.00"},
            {"metric_name": "operating_margin", "status": "valid", "value": "12.00"},
        ]
    }
    mkt_dom = {
        "company_overview": {"name": "LevCo"},
        "bullish_factors": ["Strong revenue backlog expansion"],
        "market_positioning": {
            "price_analytics": {
                "observation_count": 30,
                "annualized_volatility_pct": "42.0",
                "max_drawdown_pct": "-32.0",
            }
        },
    }
    risk_rep, _ = analyze_risks(
        financial_domain=fin_dom,
        market_domain=mkt_dom,
        economic_domain={
            "economic_overview": {"series_count": 2},
            "macroeconomic_risks": ["High rates"],
        },
        portfolio_domain=None,
        risk_disclosures=[],
        evidence_ids=[str(uuid4())],
        calculation_ids=[],
    )
    assert risk_rep.risk_severity["financial"] == RiskSeverity.HIGH
    assert risk_rep.risk_severity["market"] == RiskSeverity.HIGH
    assert risk_rep.overall_risk_assessment["classification"] in (
        RiskSeverity.HIGH,
        RiskSeverity.CRITICAL,
    )
    assert "weight_sensitivity" in risk_rep.overall_risk_assessment
    assert any("Conflicting signals" in t for t in risk_rep.risk_trends)


def test_portfolio_benchmark_concentration_correlation_and_currency_mismatch() -> None:
    holdings = [
        {
            "ticker": "AAA",
            "quantity": "9",
            "current_price": "100",
            "currency": "USD",
            "sector": "TECH",
            "country": "US",
            "asset_class": "equity",
        },
        {
            "ticker": "BBB",
            "quantity": "1",
            "current_price": "100",
            "currency": "USD",
            "sector": "TECH",
            "country": "US",
            "asset_class": "equity",
        },
    ]
    # 6 matching dates -> 5 return intervals satisfying min correlation window of 5.
    histories = {
        "AAA": [
            {"date": "2026-01-01", "close_price": "100", "adjusted_close": "95"},
            {"date": "2026-01-02", "close_price": "102", "adjusted_close": "97"},
            {"date": "2026-01-03", "close_price": "101", "adjusted_close": "96"},
            {"date": "2026-01-04", "close_price": "104", "adjusted_close": "99"},
            {"date": "2026-01-05", "close_price": "106", "adjusted_close": "101"},
            {"date": "2026-01-06", "close_price": "108", "adjusted_close": "103"},
        ],
        "BBB": [
            {"date": "2026-01-01", "close_price": "50"},
            {"date": "2026-01-02", "close_price": "51"},
            {"date": "2026-01-03", "close_price": "50"},
            {"date": "2026-01-04", "close_price": "52"},
            {"date": "2026-01-05", "close_price": "53"},
            {"date": "2026-01-06", "close_price": "54"},
        ],
    }
    report, warnings = analyze_portfolio(
        portfolio_name="Concentrated Fund",
        base_currency="USD",
        holdings=holdings,
        raw_price_histories=histories,
        benchmark={"name": "FTSE EUR", "currency": "EUR", "total_return_pct": "5.0"},
    )
    # Weights 90% and 10% -> HHI = 0.9^2 + 0.1^2 = 0.82 -> Effective N = 1/0.82 = 1.219512
    assert Decimal(report.concentration_analysis["hhi_concentration"]) == Decimal("0.820000")
    assert Decimal(report.concentration_analysis["top_1_weight_pct"]) == Decimal("90.000000")
    assert report.historical_performance["realized_return_pct"] is not None
    assert report.correlation_analysis["matrix"]["AAA"]["BBB"] is not None
    assert report.benchmark_comparison["status"] == "currency_mismatch"
    assert warnings
    assert all(s["is_hypothetical"] is True for s in report.scenario_analysis)


def test_economic_research_revisions_real_vs_nominal_and_geography_guard() -> None:
    ev_id = str(uuid4())
    indicators = [
        {
            "indicator_code": "REAL_GDP_GROWTH",
            "indicator_name": "Real GDP",
            "geographic_scope": "country",
            "country_code": "US",
            "observation_period": "2026-Q1",
            "value": "2.1",
            "unit": "percent",
            "revision_number": 1,
            "publication_date": "2026-04-28",
            "is_preliminary": True,
            "evidence_id": ev_id,
        },
        {
            "indicator_code": "REAL_GDP_GROWTH",
            "indicator_name": "Real GDP",
            "geographic_scope": "country",
            "country_code": "US",
            "observation_period": "2026-Q1",
            "value": "2.4",
            "unit": "percent",
            "revision_number": 2,
            "publication_date": "2026-05-28",
            "is_preliminary": False,
            "evidence_id": ev_id,
        },
        {
            "indicator_code": "FED_FUNDS_RATE",
            "indicator_name": "Fed Funds Rate",
            "geographic_scope": "country",
            "country_code": "US",
            "observation_period": "2026-05",
            "value": "5.25",
            "unit": "percent",
            "revision_number": 1,
            "evidence_id": ev_id,
        },
        {
            "indicator_code": "CPI_YOY",
            "indicator_name": "CPI YoY",
            "geographic_scope": "country",
            "country_code": "US",
            "observation_period": "2026-05",
            "value": "3.60",
            "unit": "percent",
            "revision_number": 1,
            "evidence_id": ev_id,
        },
    ]
    report, warnings = analyze_economic_environment(
        indicators=indicators,
        target_geography="JP",
        target_sector="FINTECH",
        policy_notes=[],
        forecasts=[{"indicator": "GDP", "value": "2.6%"}],
    )
    assert report.economic_overview["revisions_detected_count"] == 1
    assert Decimal(report.economic_overview["implied_real_policy_spread_pct"]) == Decimal(
        "1.650000"
    )
    assert report.gdp_analysis["measure_basis"] == "real"
    assert report.economic_outlook["forecasts_supplied"][0]["is_forecast_not_fact"] is True
    assert any("Geographic scope mismatch" in w for w in warnings)


async def test_investment_committee_contradictions_dedupe_and_failed_upstream_guard() -> None:
    shared_ev_id = uuid4()
    mkt_up = UpstreamOutputSummary(
        task_key="market_research",
        agent_type="market_research",
        agent_version="1.0.0",
        status=AgentExecutionStatus.SUCCEEDED,
        summary="Bullish enterprise deal momentum",
        confidence_score=0.8,
        evidence_ids=[shared_ev_id],
        domain_analysis={"bullish_factors": ["Major cloud win"], "bearish_factors": []},
    )
    fin_up = UpstreamOutputSummary(
        task_key="financial_statement",
        agent_type="financial_statement",
        agent_version="1.0.0",
        status=AgentExecutionStatus.SUCCEEDED,
        summary="Weak cash conversion and high leverage",
        confidence_score=0.8,
        evidence_ids=[shared_ev_id],
        domain_analysis={
            "financial_overview": {"status": "ok"},
            "financial_strengths": [],
            "financial_weaknesses": ["Negative free cash flow"],
            "profitability_assessment": "Operating margin=4%",
            "liquidity_assessment": "Current ratio=0.8x",
            "leverage_assessment": "D/E=3.1x",
        },
    )
    failed_risk = UpstreamOutputSummary(
        task_key="risk_analysis",
        agent_type="risk_analysis",
        agent_version="1.0.0",
        status=AgentExecutionStatus.FAILED,
        summary="Failed risk execution",
        confidence_score=0.0,
    )

    rep, _ = synthesize_committee_assessment(
        upstream_outputs={
            "market_research": mkt_up,
            "financial_statement": fin_up,
            "risk_analysis": failed_risk,
        },
        explicit_evidence_ids=[],
        explicit_calculation_ids=[],
    )
    # 1. Shared evidence cited by 2 agents deduplicated cleanly (`unique_evidence_count == 1`).
    assert rep.research_completeness["unique_evidence_count"] == 1
    assert rep.research_completeness["duplicate_citation_count"] == 1
    # 2. Failed upstream agent excluded & forced conservative INSUFFICIENT_INFORMATION.
    assert any(
        "risk_analysis" in item for item in rep.research_completeness["failed_or_missing_agents"]
    )
    assert (
        rep.overall_assessment["classification"] == CommitteeClassification.INSUFFICIENT_INFORMATION
    )
    # 3. Bullish vs bearish conflict preserved cleanly without fabricated fair value.
    assert rep.cross_agent_conflicts
    assert rep.valuation_context["fair_value_estimate"] == "unavailable"
    assert rep.overall_assessment["is_investment_advice"] is False

    # Also test runtime validation rejecting MCP calls inside InvestmentCommitteeAgent directly.
    runtime = AgentRuntime()
    ic_agent = build_default_agent_registry().get(AgentType.INVESTMENT_COMMITTEE)
    ws_id = uuid4()
    run_id = uuid4()
    bad_ic_input = AgentInput(
        workspace_id=ws_id,
        run_id=run_id,
        execution_id=uuid4(),
        task_id=uuid4(),
        attempt_number=1,
        correlation_id="corr-ic",
        task_key="investment_committee",
        agent_type=AgentType.INVESTMENT_COMMITTEE,
        agent_version="1.0.0",
        research_context=ResearchContext(
            workspace_id=ws_id,
            run_id=run_id,
            correlation_id="corr-ic",
            initiated_by_user_id=uuid4(),
            query="Synthesize AAPL",
            research_category=ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH,
        ),
        mcp_tool_requests=[{"server_id": str(uuid4()), "tool_name": "get_financial_quote"}],
    )
    outcome = await runtime.execute_agent(ic_agent, bad_ic_input)
    assert outcome.status == AgentExecutionStatus.FAILED
