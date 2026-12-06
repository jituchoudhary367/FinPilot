"""Structured output schemas for the Financial Statement Agent."""

from typing import Any

from pydantic import BaseModel, Field


class RatioAssessmentItem(BaseModel):
    """Structured ratio entry preserving reported vs deterministic Phase 5 calculated lineage."""

    metric_name: str
    value: str | None = None
    unit: str | None = None
    currency: str | None = None
    status: str
    source_kind: str  # "phase5_persisted" | "phase5_runtime_calculated" | "unavailable"
    formula: str
    formula_version: str
    calculation_id: str | None = None
    interpretation: str


class FinancialStatementReport(BaseModel):
    """Complete domain output schema emitted by the Financial Statement Agent."""

    financial_overview: dict[str, Any] = Field(default_factory=dict)
    income_statement_analysis: dict[str, Any] = Field(default_factory=dict)
    balance_sheet_analysis: dict[str, Any] = Field(default_factory=dict)
    cash_flow_analysis: dict[str, Any] = Field(default_factory=dict)
    financial_ratios: list[RatioAssessmentItem] = Field(default_factory=list)
    historical_trends: dict[str, Any] = Field(default_factory=dict)
    profitability_assessment: str
    liquidity_assessment: str
    leverage_assessment: str
    cash_flow_assessment: str
    earnings_quality_observations: list[str] = Field(default_factory=list)
    financial_strengths: list[str] = Field(default_factory=list)
    financial_weaknesses: list[str] = Field(default_factory=list)
    financial_findings: list[dict[str, Any]] = Field(default_factory=list)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
    calculations: list[dict[str, Any]] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
