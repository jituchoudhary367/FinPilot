"""Structured domain output schema for the Market Research Agent."""

from typing import Any

from pydantic import BaseModel, Field


class MarketResearchReport(BaseModel):
    """Structured Market Research domain report preserving citations and uncertainty."""

    company_overview: dict[str, Any] = Field(default_factory=dict)
    business_model: dict[str, Any] = Field(default_factory=dict)
    industry_analysis: dict[str, Any] = Field(default_factory=dict)
    competitive_landscape: dict[str, Any] = Field(default_factory=dict)
    market_positioning: dict[str, Any] = Field(default_factory=dict)
    market_developments: list[dict[str, Any]] = Field(default_factory=list)
    growth_drivers: list[str] = Field(default_factory=list)
    market_risks: list[str] = Field(default_factory=list)
    bullish_factors: list[str] = Field(default_factory=list)
    bearish_factors: list[str] = Field(default_factory=list)
    neutral_factors: list[str] = Field(default_factory=list)
    market_outlook: dict[str, Any] = Field(default_factory=dict)
    findings: list[dict[str, Any]] = Field(default_factory=list)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
