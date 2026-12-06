"""Structured domain output schema for the Portfolio Analysis Agent."""

from typing import Any

from pydantic import BaseModel, Field


class PortfolioAnalysisReport(BaseModel):
    """Complete quantitative output schema emitted by the Portfolio Analysis Agent."""

    portfolio_overview: dict[str, Any] = Field(default_factory=dict)
    holdings_analysis: list[dict[str, Any]] = Field(default_factory=list)
    asset_allocation: dict[str, str] = Field(default_factory=dict)
    sector_exposure: dict[str, str] = Field(default_factory=dict)
    geographic_exposure: dict[str, str] = Field(default_factory=dict)
    currency_exposure: dict[str, str] = Field(default_factory=dict)
    concentration_analysis: dict[str, Any] = Field(default_factory=dict)
    historical_performance: dict[str, Any] = Field(default_factory=dict)
    benchmark_comparison: dict[str, Any] = Field(default_factory=dict)
    volatility_analysis: dict[str, Any] = Field(default_factory=dict)
    drawdown_analysis: dict[str, Any] = Field(default_factory=dict)
    correlation_analysis: dict[str, Any] = Field(default_factory=dict)
    scenario_analysis: list[dict[str, Any]] = Field(default_factory=list)
    portfolio_risks: list[str] = Field(default_factory=list)
    diversification_assessment: str
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
