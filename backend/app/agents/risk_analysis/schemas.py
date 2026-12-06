"""Structured domain output schemas for the Risk Analysis Agent."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class RiskSeverity(StrEnum):
    """Controlled risk classification levels."""

    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"


class RiskRegisterEntry(BaseModel):
    """Explainable individual risk item inside the structured risk register."""

    risk_id: str
    risk_category: str  # financial | business | market | regulatory | macroeconomic
    description: str
    evidence_ids: list[str] = Field(default_factory=list)
    calculation_ids: list[str] = Field(default_factory=list)
    likelihood: RiskSeverity
    potential_impact: RiskSeverity
    severity: RiskSeverity
    time_horizon: str  # short_term | medium_term | long_term | multi_horizon
    supporting_metrics: dict[str, Any] = Field(default_factory=dict)
    mitigation_factors: list[str] = Field(default_factory=list)
    residual_uncertainty: str


class RiskAnalysisReport(BaseModel):
    """Complete domain report produced by the Risk Analysis Agent."""

    overall_risk_assessment: dict[str, Any] = Field(default_factory=dict)
    financial_risks: list[RiskRegisterEntry] = Field(default_factory=list)
    business_risks: list[RiskRegisterEntry] = Field(default_factory=list)
    market_risks: list[RiskRegisterEntry] = Field(default_factory=list)
    regulatory_risks: list[RiskRegisterEntry] = Field(default_factory=list)
    macroeconomic_risks: list[RiskRegisterEntry] = Field(default_factory=list)
    risk_register: list[RiskRegisterEntry] = Field(default_factory=list)
    risk_severity: dict[str, str] = Field(default_factory=dict)
    risk_mitigations: list[str] = Field(default_factory=list)
    risk_trends: list[str] = Field(default_factory=list)
    critical_concerns: list[str] = Field(default_factory=list)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
