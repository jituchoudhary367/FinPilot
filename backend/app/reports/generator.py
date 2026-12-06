"""Deterministic structured Research Report builder using persisted Phase 3-8 data."""

import contextlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.orchestration_types import AgentType
from app.core.quality_types import QAStatus
from app.models.company import Company
from app.models.economic_indicator import EconomicIndicator
from app.models.evidence import EvidenceRecord
from app.models.financial_metric import FinancialMetric
from app.models.market_data import MarketData
from app.models.orchestration import AgentOutputRecord, ResearchRun, WorkflowExecution
from app.models.portfolio import Portfolio
from app.models.quality import ClaimVerificationRecord, QualityGateOutcome, ResearchQAReport
from app.models.security import Security
from app.models.source import Source
from app.reports.contracts import (
    AssumptionsLimitationsSection,
    CompanyOverviewSection,
    CoverMetadataSection,
    EconomicContextSection,
    EvidenceAppendixItem,
    ExecutiveSummarySection,
    FinancialStatementSection,
    GeneratedReportDocument,
    IndustryMarketSection,
    InvestmentCommitteeSection,
    KeyFindingItem,
    PortfolioAnalysisSection,
    ResearchQASection,
    RiskAssessmentSection,
)


def _dedupe_strs(items: list[str]) -> list[str]:
    return list(dict.fromkeys(s.strip() for s in items if s and str(s).strip()))


async def build_report_from_research(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    run: ResearchRun,
    execution: WorkflowExecution | None,
    outputs: list[AgentOutputRecord],
    qa_report: ResearchQAReport | None,
    title_override: str | None = None,
) -> tuple[GeneratedReportDocument, dict[str, Any], dict[str, str], list[str], list[str]]:
    """Build a 13-section typed Research Report from persisted outputs & QA results."""
    now = datetime.now(tz=UTC)
    by_agent: dict[str, AgentOutputRecord] = {o.agent_type: o for o in outputs}
    agent_versions: dict[str, str] = {o.agent_type: o.agent_version for o in outputs}

    all_evidence_ids: list[str] = []
    all_calc_ids: list[str] = []
    for o in outputs:
        for ref in o.evidence_refs:
            if isinstance(ref, dict) and ref.get("evidence_id"):
                all_evidence_ids.append(str(ref["evidence_id"]))
        for cid in o.calculation_refs:
            all_calc_ids.append(str(cid))
        for f in o.findings:
            if isinstance(f, dict):
                for eid in f.get("evidence_refs") or []:
                    all_evidence_ids.append(str(eid))
                for cid in f.get("calculation_refs") or []:
                    all_calc_ids.append(str(cid))

    for eid in (run.research_context or {}).get("evidence_ids") or []:
        all_evidence_ids.append(str(eid))
    for cid in (run.research_context or {}).get("calculation_ids") or []:
        all_calc_ids.append(str(cid))

    unique_ev_ids = _dedupe_strs(all_evidence_ids)
    unique_calc_ids = _dedupe_strs(all_calc_ids)

    # Fetch Company, Securities, Portfolio, QA Claims & Gates, and Evidence + Sources via RLS.
    company: Company | None = None
    securities: list[Security] = []
    if run.target_company_id is not None:
        company = await db.scalar(
            select(Company).where(
                Company.workspace_id == workspace_id,
                Company.id == run.target_company_id,
            )
        )
        securities = list(
            (
                await db.scalars(
                    select(Security).where(
                        Security.workspace_id == workspace_id,
                        Security.company_id == run.target_company_id,
                    )
                )
            ).all()
        )

    portfolio: Portfolio | None = None
    if run.target_portfolio_id is not None:
        portfolio = await db.scalar(
            select(Portfolio).where(
                Portfolio.workspace_id == workspace_id,
                Portfolio.id == run.target_portfolio_id,
            )
        )

    claim_status_map: dict[str, str] = {}
    gate_rows: list[QualityGateOutcome] = []
    if qa_report is not None:
        gate_rows = list(
            (
                await db.scalars(
                    select(QualityGateOutcome).where(
                        QualityGateOutcome.workspace_id == workspace_id,
                        QualityGateOutcome.qa_id == qa_report.id,
                    )
                )
            ).all()
        )
        claim_rows = list(
            (
                await db.scalars(
                    select(ClaimVerificationRecord).where(
                        ClaimVerificationRecord.workspace_id == workspace_id,
                        ClaimVerificationRecord.qa_report_id == qa_report.id,
                    )
                )
            ).all()
        )
        for cr in claim_rows:
            claim_status_map[cr.claim_id] = cr.verification_status

    ev_rows: list[EvidenceRecord] = []
    sources_by_id: dict[UUID, Source] = {}
    parsed_ev_uuids = []
    for eid in unique_ev_ids:
        with contextlib.suppress(ValueError):
            parsed_ev_uuids.append(UUID(eid))
    if parsed_ev_uuids:
        ev_rows = list(
            (
                await db.scalars(
                    select(EvidenceRecord).where(
                        EvidenceRecord.workspace_id == workspace_id,
                        EvidenceRecord.id.in_(parsed_ev_uuids),
                    )
                )
            ).all()
        )
        src_ids = {r.source_id for r in ev_rows}
        if src_ids:
            src_rows = list((await db.scalars(select(Source).where(Source.id.in_(src_ids)))).all())
            sources_by_id = {s.id: s for s in src_rows}

    # Historical FinancialMetric rows & MarketData price series for real persisted charts.
    hist_metrics_rows: list[dict[str, Any]] = []
    if run.target_company_id is not None:
        fm_rows = list(
            (
                await db.scalars(
                    select(FinancialMetric)
                    .where(
                        FinancialMetric.workspace_id == workspace_id,
                        FinancialMetric.company_id == run.target_company_id,
                    )
                    .order_by(FinancialMetric.period_end.asc(), FinancialMetric.metric_code.asc())
                )
            ).all()
        )
        for m in fm_rows:
            hist_metrics_rows.append(
                {
                    "metric_code": m.metric_code,
                    "metric_name": m.metric_name,
                    "value": str(m.value),
                    "unit": m.unit,
                    "currency": m.currency,
                    "reporting_period_type": m.reporting_period_type,
                    "period_start": m.period_start.isoformat(),
                    "period_end": m.period_end.isoformat(),
                    "evidence_id": str(m.evidence_id),
                }
            )

    price_series: list[dict[str, Any]] = []
    price_currency: str | None = None
    if securities:
        sec_ids = [s.id for s in securities]
        bar_rows = list(
            (
                await db.scalars(
                    select(MarketData)
                    .where(
                        MarketData.workspace_id == workspace_id,
                        MarketData.security_id.in_(sec_ids),
                    )
                    .order_by(MarketData.observation_timestamp.asc())
                    .limit(120)
                )
            ).all()
        )
        for b in bar_rows:
            price_currency = price_currency or b.currency
            price_series.append(
                {
                    "timestamp": b.observation_timestamp.isoformat(),
                    "close_price": str(b.close_price),
                    "adjusted_close": str(b.adjusted_close) if b.adjusted_close else None,
                    "volume": str(b.volume) if b.volume else None,
                    "currency": b.currency,
                }
            )

    eco_db_rows: list[dict[str, Any]] = []
    if str(AgentType.ECONOMIC_RESEARCH) in by_agent:
        ind_rows = list(
            (
                await db.scalars(
                    select(EconomicIndicator)
                    .where(EconomicIndicator.workspace_id == workspace_id)
                    .order_by(EconomicIndicator.observation_period.asc())
                    .limit(100)
                )
            ).all()
        )
        for ind in ind_rows:
            eco_db_rows.append(
                {
                    "indicator_code": ind.indicator_code,
                    "indicator_name": ind.indicator_name,
                    "value": str(ind.value),
                    "unit": ind.unit,
                    "geography": ind.country_code or ind.geographic_scope,
                    "geographic_scope": ind.geographic_scope,
                    "observation_period": ind.observation_period,
                    "observation_date": (
                        ind.publication_date.isoformat()
                        if ind.publication_date
                        else ind.observation_period
                    ),
                    "frequency": ind.frequency,
                    "revision_number": ind.revision_number,
                }
            )

    # Extract domain payloads cleanly from AgentOutputRecord.raw_payload.
    def _domain(atype: AgentType) -> dict[str, Any]:
        rec = by_agent.get(str(atype))
        if rec is None or not isinstance(rec.raw_payload, dict):
            return {}
        return dict(rec.raw_payload.get("domain_analysis") or {})

    mkt_dom = _domain(AgentType.MARKET_RESEARCH)
    fin_dom = _domain(AgentType.FINANCIAL_STATEMENT)
    risk_dom = _domain(AgentType.RISK_ANALYSIS)
    port_dom = _domain(AgentType.PORTFOLIO_ANALYSIS)
    eco_dom = _domain(AgentType.ECONOMIC_RESEARCH)
    ic_dom = _domain(AgentType.INVESTMENT_COMMITTEE)

    tickers = list((run.research_context or {}).get("tickers") or [])
    entity_label = (
        company.name
        if company
        else portfolio.name
        if portfolio
        else (", ".join(tickers) if tickers else None)
    )
    resolved_title = (
        title_override
        or run.title
        or f"{run.research_category.replace('_', ' ').title()}: {entity_label or run.query[:60]}"
    )
    reporting_period = None
    if isinstance(fin_dom.get("financial_overview"), dict):
        reporting_period = fin_dom["financial_overview"].get("latest_period")
    if not reporting_period:
        scope_params = (run.research_context or {}).get("parameters") or {}
        if isinstance(scope_params, dict):
            reporting_period = scope_params.get("reporting_period")

    qa_status = qa_report.qa_status if qa_report else str(QAStatus.PENDING)
    is_failed_qa = qa_status == str(QAStatus.FAILED)
    gen_mode = "diagnostic_draft" if is_failed_qa else "standard"
    approved_for_export = qa_status in (
        str(QAStatus.PASSED),
        str(QAStatus.PASSED_WITH_WARNINGS),
        str(QAStatus.NEEDS_REVIEW),
    )

    cover = CoverMetadataSection(
        title=resolved_title[:240],
        entity=entity_label,
        research_type=run.research_category,
        workspace_id=workspace_id,
        research_id=run.id,
        workflow_execution_id=execution.id if execution else None,
        parent_run_id=run.parent_run_id,
        qa_report_id=qa_report.id if qa_report else None,
        qa_status=qa_status,
        generation_mode=gen_mode,
        is_approved_for_export=approved_for_export,
        generated_at=now,
        reporting_period=str(reporting_period) if reporting_period else None,
        agent_versions=agent_versions,
    )

    # Assemble Key Findings across all outputs, tracking which findings cite each evidence ID.
    key_findings: list[KeyFindingItem] = []
    ev_to_findings: dict[str, list[str]] = {}
    all_assumptions: list[str] = []
    all_limitations: list[str] = []
    all_unresolved: list[str] = []
    unverified_cnt = 0

    for o in outputs:
        all_assumptions.extend(o.assumptions or [])
        all_limitations.extend(o.limitations or [])
        all_unresolved.extend(o.unresolved_questions or [])
        for idx, f in enumerate(o.findings or []):
            if not isinstance(f, dict):
                continue
            fid = str(f.get("finding_id") or f"{o.agent_type}-finding-{idx}")
            ctype = str(f.get("claim_type") or "interpretation")
            if ctype == "unverified_claim":
                unverified_cnt += 1
            f_eids = [str(x) for x in (f.get("evidence_refs") or [])]
            for eid in f_eids:
                ev_to_findings.setdefault(eid, []).append(f.get("title") or fid)
            key_findings.append(
                KeyFindingItem(
                    finding_id=fid,
                    agent_type=o.agent_type,
                    agent_version=o.agent_version,
                    title=str(f.get("title") or "Research Finding"),
                    statement=str(f.get("statement") or ""),
                    finding_type=str(f.get("finding_type") or "observation"),
                    claim_type=ctype,
                    confidence=float(f.get("confidence", 0.5)),
                    reporting_period=f.get("reporting_period"),
                    evidence_refs=f_eids,
                    calculation_refs=[str(x) for x in (f.get("calculation_refs") or [])],
                    metric_refs=[str(x) for x in (f.get("metric_refs") or [])],
                    verification_status=claim_status_map.get(fid),
                    rationale=f.get("rationale"),
                    limitations=[str(x) for x in (f.get("limitations") or [])],
                )
            )

    if is_failed_qa:
        all_limitations.insert(
            0,
            "DIAGNOSTIC DRAFT ONLY: Research QA failed blocking quality gates; review hard "
            "failures before treating any conclusions as validated research.",
        )

    # Build individual sections cleanly without inventing absent records.
    overall_assessment_txt = ic_dom.get("executive_assessment") or (
        outputs[-1].summary if outputs else "No completed specialist outputs persisted."
    )
    ic_overall = ic_dom.get("overall_assessment") or {}
    exec_summary = ExecutiveSummarySection(
        overall_assessment=overall_assessment_txt,
        classification=ic_overall.get("classification"),
        major_findings=[f"{kf.title}: {kf.statement}" for kf in key_findings[:6]],
        key_strengths=list(fin_dom.get("financial_strengths") or [])[:5],
        key_weaknesses=list(fin_dom.get("financial_weaknesses") or [])[:5],
        important_risks=list(risk_dom.get("critical_concerns") or [])[:5],
        critical_uncertainties=_dedupe_strs(all_unresolved)[:6],
        research_completeness=dict(ic_dom.get("research_completeness") or {}),
    )

    comp_overview_dom = mkt_dom.get("company_overview") or {}
    company_section = CompanyOverviewSection(
        available=bool(company or comp_overview_dom.get("name")),
        company_name=company.name if company else comp_overview_dom.get("name"),
        sector=company.sector if company else comp_overview_dom.get("sector"),
        industry=company.industry if company else comp_overview_dom.get("industry"),
        country=company.country if company else comp_overview_dom.get("country"),
        exchange=company.exchange if company else comp_overview_dom.get("exchange"),
        ticker=securities[0].ticker if securities else (tickers[0] if tickers else None),
        business_model=dict(mkt_dom.get("business_model") or {}),
        securities=[
            {
                "id": str(s.id),
                "ticker": s.ticker,
                "exchange": s.exchange,
                "currency": s.currency,
                "security_type": s.security_type,
            }
            for s in securities
        ],
        omission_reason=(
            None
            if (company or comp_overview_dom.get("name"))
            else "No target company profile associated with this research run."
        ),
    )

    mkt_available = bool(mkt_dom)
    industry_market = IndustryMarketSection(
        available=mkt_available,
        industry_analysis=dict(mkt_dom.get("industry_analysis") or {}),
        competitive_landscape=dict(mkt_dom.get("competitive_landscape") or {}),
        market_positioning=dict(mkt_dom.get("market_positioning") or {}),
        market_developments=list(mkt_dom.get("market_developments") or []),
        growth_drivers=list(mkt_dom.get("growth_drivers") or []),
        price_series=price_series,
        price_series_currency=price_currency,
        omission_reason=None if mkt_available else "Market Research Agent was not part of run.",
    )

    fin_available = bool(fin_dom)
    financial_section = FinancialStatementSection(
        available=fin_available,
        financial_overview=dict(fin_dom.get("financial_overview") or {}),
        income_statement_analysis=dict(fin_dom.get("income_statement_analysis") or {}),
        balance_sheet_analysis=dict(fin_dom.get("balance_sheet_analysis") or {}),
        cash_flow_analysis=dict(fin_dom.get("cash_flow_analysis") or {}),
        financial_ratios=list(fin_dom.get("financial_ratios") or []),
        historical_trends=dict(fin_dom.get("historical_trends") or {}),
        historical_metrics_rows=hist_metrics_rows,
        earnings_quality_observations=list(fin_dom.get("earnings_quality_observations") or []),
        omission_reason=(
            None if fin_available else "Financial Statement Agent was not part of this run."
        ),
    )

    risk_available = bool(risk_dom)
    risk_section = RiskAssessmentSection(
        available=risk_available,
        overall_risk_assessment=dict(risk_dom.get("overall_risk_assessment") or {}),
        risk_severity={str(k): str(v) for k, v in (risk_dom.get("risk_severity") or {}).items()},
        risk_register=list(risk_dom.get("risk_register") or []),
        risk_mitigations=list(risk_dom.get("risk_mitigations") or []),
        critical_concerns=list(risk_dom.get("critical_concerns") or []),
        omission_reason=None if risk_available else "Risk Analysis Agent did not produce output.",
    )

    port_applicable = bool(
        port_dom and port_dom.get("portfolio_overview", {}).get("status") != "unavailable"
    )
    portfolio_section = PortfolioAnalysisSection(
        applicable=port_applicable,
        portfolio_overview=dict(port_dom.get("portfolio_overview") or {}),
        holdings_analysis=list(port_dom.get("holdings_analysis") or []),
        asset_allocation={
            str(k): str(v) for k, v in (port_dom.get("asset_allocation") or {}).items()
        },
        sector_exposure={
            str(k): str(v) for k, v in (port_dom.get("sector_exposure") or {}).items()
        },
        geographic_exposure={
            str(k): str(v) for k, v in (port_dom.get("geographic_exposure") or {}).items()
        },
        currency_exposure={
            str(k): str(v) for k, v in (port_dom.get("currency_exposure") or {}).items()
        },
        concentration_analysis=dict(port_dom.get("concentration_analysis") or {}),
        historical_performance=dict(port_dom.get("historical_performance") or {}),
        diversification_assessment=port_dom.get("diversification_assessment"),
        scenario_analysis=list(port_dom.get("scenario_analysis") or []),
        omission_reason=(
            None
            if port_applicable
            else "No target portfolio or portfolio holdings were supplied for this research run."
        ),
    )

    eco_available = bool(eco_dom)
    eco_series = list(eco_dom.get("economic_indicators") or []) or eco_db_rows
    economic_section = EconomicContextSection(
        available=eco_available,
        economic_overview=dict(eco_dom.get("economic_overview") or {}),
        economic_indicators=eco_series,
        monetary_policy=dict(eco_dom.get("monetary_policy") or {}),
        fiscal_policy=dict(eco_dom.get("fiscal_policy") or {}),
        economic_outlook=dict(eco_dom.get("economic_outlook") or {}),
        industry_implications=list(eco_dom.get("industry_implications") or []),
        company_implications=list(eco_dom.get("company_implications") or []),
        omission_reason=(
            None if eco_available else "Economic Research Agent was not part of this run."
        ),
    )

    ic_available = bool(ic_dom)
    ic_section = InvestmentCommitteeSection(
        available=ic_available,
        executive_assessment=ic_dom.get("executive_assessment"),
        investment_thesis=dict(ic_dom.get("investment_thesis") or {}),
        bullish_case=list(ic_dom.get("bullish_case") or []),
        bearish_case=list(ic_dom.get("bearish_case") or []),
        neutral_case=list(ic_dom.get("neutral_case") or []),
        cross_agent_agreements=list(ic_dom.get("cross_agent_agreements") or []),
        cross_agent_conflicts=list(ic_dom.get("cross_agent_conflicts") or []),
        valuation_context=dict(ic_dom.get("valuation_context") or {}),
        overall_assessment=dict(ic_overall),
        omission_reason=(
            None if ic_available else "Investment Committee synthesis was not part of this run."
        ),
    )

    assumptions_section = AssumptionsLimitationsSection(
        assumptions=_dedupe_strs(all_assumptions),
        limitations=_dedupe_strs(all_limitations),
        unresolved_questions=_dedupe_strs(all_unresolved),
        missing_data_notices=[
            m.get("reason")
            for m in (qa_report.missing_evidence if qa_report else [])
            if isinstance(m, dict) and m.get("reason")
        ],
        unverified_claim_count=unverified_cnt,
    )

    qa_section = ResearchQASection(
        qa_report_id=qa_report.id if qa_report else None,
        qa_status=qa_status,
        overall_score=float(qa_report.overall_score)
        if qa_report and qa_report.overall_score is not None
        else None,
        dimension_scores=dict(qa_report.dimension_scores) if qa_report else {},
        quality_gate_results=[
            {
                "gate_name": g.gate_name,
                "metric_name": g.metric_name,
                "threshold_value": str(g.threshold_value)
                if g.threshold_value is not None
                else None,
                "observed_value": str(g.observed_value) if g.observed_value is not None else None,
                "severity": g.severity,
                "is_blocking": g.is_blocking,
                "passed": g.passed,
                "reason": g.reason,
            }
            for g in gate_rows
        ],
        hard_failures=list(qa_report.hard_failures) if qa_report else [],
        warnings=list(qa_report.warnings) if qa_report else [],
        verified_claims=qa_report.verified_claims if qa_report else 0,
        unsupported_claims=qa_report.unsupported_claims if qa_report else 0,
        contradicted_claims=qa_report.contradicted_claims if qa_report else 0,
        unverifiable_claims=qa_report.unverifiable_claims if qa_report else 0,
        numerical_discrepancies=list(qa_report.numerical_discrepancies) if qa_report else [],
        missing_evidence=list(qa_report.missing_evidence) if qa_report else [],
        diagnostic_notice=(
            "FAILED QA: This report is strictly a diagnostic draft and cannot be presented as "
            "approved or quality-validated research."
            if is_failed_qa
            else "Automated QA reflects rule/evidence checks under supplied inputs, never a "
            "guarantee of universal truth or investment outcomes."
        ),
    )

    evidence_appendix: list[EvidenceAppendixItem] = []
    for ev in ev_rows:
        src = sources_by_id.get(ev.source_id)
        evidence_appendix.append(
            EvidenceAppendixItem(
                evidence_id=str(ev.id),
                title=ev.title,
                source_name=src.name if src else None,
                provider_code=src.provider_code if src else None,
                trust_tier=src.trust_tier if src else None,
                evidence_type=ev.evidence_type,
                validation_status=ev.validation_status,
                source_url=ev.source_url,
                publication_date=ev.publication_date.isoformat() if ev.publication_date else None,
                retrieval_timestamp=ev.retrieval_timestamp.isoformat(),
                linked_findings=_dedupe_strs(ev_to_findings.get(str(ev.id), [])),
            )
        )

    doc = GeneratedReportDocument(
        cover=cover,
        executive_summary=exec_summary,
        company_overview=company_section,
        industry_and_market=industry_market,
        financial_statements=financial_section,
        risk_assessment=risk_section,
        portfolio_analysis=portfolio_section,
        economic_context=economic_section,
        investment_committee=ic_section,
        key_findings=key_findings,
        assumptions_and_limitations=assumptions_section,
        research_qa=qa_section,
        sources_and_evidence=evidence_appendix,
    )

    section_metadata = {
        "company_overview": company_section.available,
        "industry_and_market": industry_market.available,
        "financial_statements": financial_section.available,
        "risk_assessment": risk_section.available,
        "portfolio_analysis": portfolio_section.applicable,
        "economic_context": economic_section.available,
        "investment_committee": ic_section.available,
        "key_findings_count": len(key_findings),
        "evidence_count": len(evidence_appendix),
    }

    return doc, section_metadata, agent_versions, unique_ev_ids, unique_calc_ids
