"""Structured domain output schema for the Investment Committee Agent."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class CommitteeClassification(StrEnum):
    """Research-only assessment classification (never personalized investment advice)."""

    POSITIVE = "POSITIVE"
    MIXED = "MIXED"
    NEGATIVE = "NEGATIVE"
    INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"


class InvestmentCommitteeReport(BaseModel):
    """Balanced, contradiction-preserving synthesis produced by Investment Committee Agent."""

    executive_assessment: str
    research_completeness: dict[str, Any] = Field(default_factory=dict)
    investment_thesis: dict[str, Any] = Field(default_factory=dict)
    bullish_case: list[str] = Field(default_factory=list)
    bearish_case: list[str] = Field(default_factory=list)
    neutral_case: list[str] = Field(default_factory=list)
    financial_assessment: str
    market_assessment: str
    risk_assessment: str
    economic_context: str
    portfolio_context: str
    valuation_context: dict[str, Any] = Field(default_factory=dict)
    cross_agent_agreements: list[str] = Field(default_factory=list)
    cross_agent_conflicts: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    key_assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    overall_assessment: dict[str, Any] = Field(default_factory=dict)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
