"""Shared findings, evidence provenance, deterministic analytics, and specialist base."""

from app.agents.shared.base_specialist import SpecializedResearchAgent
from app.agents.shared.findings import ClaimType, build_finding, dedupe_evidence_refs

__all__ = [
    "ClaimType",
    "SpecializedResearchAgent",
    "build_finding",
    "dedupe_evidence_refs",
]
