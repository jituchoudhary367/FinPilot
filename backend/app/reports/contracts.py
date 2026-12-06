"""Typed Pydantic schemas for all 13 structured FinPilot Research Report sections."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CoverMetadataSection(BaseModel):
    """Section 1: Report identification, entity, agent provenance, and QA status badge."""

    title: str
    entity: str | None = None
    research_type: str
    workspace_id: UUID
    research_id: UUID
    workflow_execution_id: UUID | None = None
    parent_run_id: UUID | None = None
    qa_report_id: UUID | None = None
    qa_status: str | None = None
    generation_mode: str = "standard"
    is_approved_for_export: bool = True
    generated_at: datetime
    reporting_period: str | None = None
    agent_versions: dict[str, str] = Field(default_factory=dict)


class ExecutiveSummarySection(BaseModel):
    """Section 2: Balanced executive overview preserving gaps and uncertainties."""

    overall_assessment: str
    classification: str | None = None
    major_findings: list[str] = Field(default_factory=list)
    key_strengths: list[str] = Field(default_factory=list)
    key_weaknesses: list[str] = Field(default_factory=list)
    important_risks: list[str] = Field(default_factory=list)
    critical_uncertainties: list[str] = Field(default_factory=list)
    research_completeness: dict[str, Any] = Field(default_factory=dict)
    non_advisory_notice: str = (
        "Decision-support research report only; not personalized investment advice or a "
        "recommendation to execute transactions."
    )


class CompanyOverviewSection(BaseModel):
    """Section 3: Company identity, business model, geography, and revenue segments."""

    available: bool = False
    company_name: str | None = None
    sector: str | None = None
    industry: str | None = None
    country: str | None = None
    exchange: str | None = None
    ticker: str | None = None
    business_model: dict[str, Any] = Field(default_factory=dict)
    securities: list[dict[str, Any]] = Field(default_factory=list)
    omission_reason: str | None = None


class IndustryMarketSection(BaseModel):
    """Section 4: Industry trends, competitors, positioning, and market price series."""

    available: bool = False
    industry_analysis: dict[str, Any] = Field(default_factory=dict)
    competitive_landscape: dict[str, Any] = Field(default_factory=dict)
    market_positioning: dict[str, Any] = Field(default_factory=dict)
    market_developments: list[dict[str, Any]] = Field(default_factory=list)
    growth_drivers: list[str] = Field(default_factory=list)
    price_series: list[dict[str, Any]] = Field(default_factory=list)
    price_series_currency: str | None = None
    omission_reason: str | None = None


class FinancialStatementSection(BaseModel):
    """Section 5: Verified statements, Phase 5 ratios, historical series, & earnings quality."""

    available: bool = False
    financial_overview: dict[str, Any] = Field(default_factory=dict)
    income_statement_analysis: dict[str, Any] = Field(default_factory=dict)
    balance_sheet_analysis: dict[str, Any] = Field(default_factory=dict)
    cash_flow_analysis: dict[str, Any] = Field(default_factory=dict)
    financial_ratios: list[dict[str, Any]] = Field(default_factory=list)
    historical_trends: dict[str, Any] = Field(default_factory=dict)
    historical_metrics_rows: list[dict[str, Any]] = Field(default_factory=list)
    earnings_quality_observations: list[str] = Field(default_factory=list)
    omission_reason: str | None = None


class RiskAssessmentSection(BaseModel):
    """Section 6: Multi-pillar risk register, severities, mitigations, and uncertainty."""

    available: bool = False
    overall_risk_assessment: dict[str, Any] = Field(default_factory=dict)
    risk_severity: dict[str, str] = Field(default_factory=dict)
    risk_register: list[dict[str, Any]] = Field(default_factory=list)
    risk_mitigations: list[str] = Field(default_factory=list)
    critical_concerns: list[str] = Field(default_factory=list)
    omission_reason: str | None = None


class PortfolioAnalysisSection(BaseModel):
    """Section 7: Optional portfolio exposures, concentration, performance, & scenarios."""

    applicable: bool = False
    portfolio_overview: dict[str, Any] = Field(default_factory=dict)
    holdings_analysis: list[dict[str, Any]] = Field(default_factory=list)
    asset_allocation: dict[str, str] = Field(default_factory=dict)
    sector_exposure: dict[str, str] = Field(default_factory=dict)
    geographic_exposure: dict[str, str] = Field(default_factory=dict)
    currency_exposure: dict[str, str] = Field(default_factory=dict)
    concentration_analysis: dict[str, Any] = Field(default_factory=dict)
    historical_performance: dict[str, Any] = Field(default_factory=dict)
    diversification_assessment: str | None = None
    scenario_analysis: list[dict[str, Any]] = Field(default_factory=list)
    omission_reason: str | None = None


class EconomicContextSection(BaseModel):
    """Section 8: Macro indicators, policy stance, outlook, and industry/company impact."""

    available: bool = False
    economic_overview: dict[str, Any] = Field(default_factory=dict)
    economic_indicators: list[dict[str, Any]] = Field(default_factory=list)
    monetary_policy: dict[str, Any] = Field(default_factory=dict)
    fiscal_policy: dict[str, Any] = Field(default_factory=dict)
    economic_outlook: dict[str, Any] = Field(default_factory=dict)
    industry_implications: list[str] = Field(default_factory=list)
    company_implications: list[str] = Field(default_factory=list)
    omission_reason: str | None = None


class InvestmentCommitteeSection(BaseModel):
    """Section 9: Cross-agent synthesis preserving agreements, conflicts, & non-advisory rules."""

    available: bool = False
    executive_assessment: str | None = None
    investment_thesis: dict[str, Any] = Field(default_factory=dict)
    bullish_case: list[str] = Field(default_factory=list)
    bearish_case: list[str] = Field(default_factory=list)
    neutral_case: list[str] = Field(default_factory=list)
    cross_agent_agreements: list[str] = Field(default_factory=list)
    cross_agent_conflicts: list[str] = Field(default_factory=list)
    valuation_context: dict[str, Any] = Field(default_factory=dict)
    overall_assessment: dict[str, Any] = Field(default_factory=dict)
    omission_reason: str | None = None


class KeyFindingItem(BaseModel):
    """Section 10 row: Verified or unverified analytical finding with provenance links."""

    finding_id: str
    agent_type: str
    agent_version: str
    title: str
    statement: str
    finding_type: str
    claim_type: str
    confidence: float
    reporting_period: str | None = None
    evidence_refs: list[str] = Field(default_factory=list)
    calculation_refs: list[str] = Field(default_factory=list)
    metric_refs: list[str] = Field(default_factory=list)
    verification_status: str | None = None
    rationale: str | None = None
    limitations: list[str] = Field(default_factory=list)


class AssumptionsLimitationsSection(BaseModel):
    """Section 11: Explicit gaps, unverified claims, methodology constraints, & questions."""

    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    missing_data_notices: list[str] = Field(default_factory=list)
    unverified_claim_count: int = 0


class ResearchQASection(BaseModel):
    """Section 12: Phase 8 Research QA status, scores, gates, hard failures, & warnings."""

    qa_report_id: UUID | None = None
    qa_status: str = "pending"
    overall_score: float | None = None
    dimension_scores: dict[str, Any] = Field(default_factory=dict)
    quality_gate_results: list[dict[str, Any]] = Field(default_factory=list)
    hard_failures: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    verified_claims: int = 0
    unsupported_claims: int = 0
    contradicted_claims: int = 0
    unverifiable_claims: int = 0
    numerical_discrepancies: list[dict[str, Any]] = Field(default_factory=list)
    missing_evidence: list[dict[str, Any]] = Field(default_factory=list)
    diagnostic_notice: str | None = None


class EvidenceAppendixItem(BaseModel):
    """Section 13 row: Workspace provenance and source attribution record."""

    evidence_id: str
    title: str | None = None
    source_name: str | None = None
    provider_code: str | None = None
    trust_tier: str | None = None
    evidence_type: str
    validation_status: str
    source_url: str | None = None
    publication_date: str | None = None
    retrieval_timestamp: str
    linked_findings: list[str] = Field(default_factory=list)


class GeneratedReportDocument(BaseModel):
    """Complete structured 13-section report synthesized strictly from persisted artifacts."""

    cover: CoverMetadataSection
    executive_summary: ExecutiveSummarySection
    company_overview: CompanyOverviewSection
    industry_and_market: IndustryMarketSection
    financial_statements: FinancialStatementSection
    risk_assessment: RiskAssessmentSection
    portfolio_analysis: PortfolioAnalysisSection
    economic_context: EconomicContextSection
    investment_committee: InvestmentCommitteeSection
    key_findings: list[KeyFindingItem] = Field(default_factory=list)
    assumptions_and_limitations: AssumptionsLimitationsSection
    research_qa: ResearchQASection
    sources_and_evidence: list[EvidenceAppendixItem] = Field(default_factory=list)
