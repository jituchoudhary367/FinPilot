"""Structured domain output schema for the Economic Research Agent."""

from typing import Any

from pydantic import BaseModel, Field


class EconomicResearchReport(BaseModel):
    """Macroeconomic domain report preserving observation dates, revisions, and scenarios."""

    economic_overview: dict[str, Any] = Field(default_factory=dict)
    gdp_analysis: dict[str, Any] = Field(default_factory=dict)
    inflation_analysis: dict[str, Any] = Field(default_factory=dict)
    interest_rate_analysis: dict[str, Any] = Field(default_factory=dict)
    employment_analysis: dict[str, Any] = Field(default_factory=dict)
    monetary_policy: dict[str, Any] = Field(default_factory=dict)
    fiscal_policy: dict[str, Any] = Field(default_factory=dict)
    economic_indicators: list[dict[str, Any]] = Field(default_factory=list)
    economic_outlook: dict[str, Any] = Field(default_factory=dict)
    scenario_analysis: list[dict[str, Any]] = Field(default_factory=list)
    industry_implications: list[str] = Field(default_factory=list)
    company_implications: list[str] = Field(default_factory=list)
    macroeconomic_risks: list[str] = Field(default_factory=list)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
