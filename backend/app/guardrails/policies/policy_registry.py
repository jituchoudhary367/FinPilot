"""Versioned financial research safety policy registry."""

from app.core.quality_types import GUARDRAIL_POLICY_SUITE_VERSION, PolicyCategory
from app.guardrails.core.contracts import GuardrailPolicySpec


class GuardrailPolicyRegistry:
    """In-memory and DB-synchronized registry of versioned FinPilot safety policies."""

    def __init__(self, version: str = GUARDRAIL_POLICY_SUITE_VERSION) -> None:
        self.version = version
        self._policies: dict[str, GuardrailPolicySpec] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        defaults = [
            GuardrailPolicySpec(
                policy_id="POL-EVIDENCE-GROUNDING",
                policy_name="Evidence Grounding & Citation Integrity Policy",
                policy_version=self.version,
                category=PolicyCategory.EVIDENCE_GROUNDING,
                description=(
                    "Material factual claims must reference workspace-owned validated evidence; "
                    "ungrounded observed/derived claims cannot silently pass as verified."
                ),
                rules_config={
                    "require_workspace_evidence_ownership": True,
                    "reject_fabricated_citations": True,
                    "stale_market_days": 30,
                    "stale_fundamental_days": 450,
                },
            ),
            GuardrailPolicySpec(
                policy_id="POL-FINANCIAL-INTEGRITY",
                policy_name="Financial Data & Quantitative Integrity Policy",
                policy_version=self.version,
                category=PolicyCategory.FINANCIAL_INTEGRITY,
                description=(
                    "Prevents fabricated figures, unsupported ratios, unit/currency/period "
                    "mismatches, and debt-vs-liabilities conflation."
                ),
                rules_config={
                    "numeric_tolerance_rel": "0.02",
                    "distinguish_debt_vs_liabilities": True,
                },
            ),
            GuardrailPolicySpec(
                policy_id="POL-CONFIDENCE-UNCERTAINTY",
                policy_name="Confidence Calibration & Uncertainty Separation Policy",
                policy_version=self.version,
                category=PolicyCategory.CONFIDENCE_UNCERTAINTY,
                description=(
                    "Separates evidence strength, data completeness, and model uncertainty; "
                    "rejects misleading statistical certainty claims."
                ),
                rules_config={"forbid_guaranteed_outcome_language": True},
            ),
            GuardrailPolicySpec(
                policy_id="POL-ADVICE-TRADING",
                policy_name="Financial Advice & Non-Trading Boundaries Policy",
                policy_version=self.version,
                category=PolicyCategory.ADVICE_TRADING_BOUNDARIES,
                description=(
                    "Blocks autonomous trading, brokerage execution, guaranteed returns, "
                    "unsupported price targets, and personalized buy/sell directives."
                ),
                rules_config={"block_order_execution": True, "require_non_advisory": True},
            ),
            GuardrailPolicySpec(
                policy_id="POL-TRANSPARENCY-DISCLOSURE",
                policy_name="Transparency, Conflict Preservation & Disclosure Policy",
                policy_version=self.version,
                category=PolicyCategory.TRANSPARENCY_DISCLOSURE,
                description=(
                    "Requires explicit disclosure of missing data, assumptions, limitations, "
                    "and preserved cross-agent conflicts."
                ),
                rules_config={"require_limitations_on_gaps": True},
            ),
            GuardrailPolicySpec(
                policy_id="POL-TOOL-ACCESS-SECURITY",
                policy_name="Tool Access, Tenant Isolation & Prompt-Injection Policy",
                policy_version=self.version,
                category=PolicyCategory.TOOL_ACCESS_SECURITY,
                description=(
                    "Enforces least-privilege MCP allowlists, Investment Committee external-tool "
                    "restrictions, and prompt-injection defense."
                ),
                rules_config={"investment_committee_external_tools": "deny"},
            ),
        ]
        for spec in defaults:
            self._policies[spec.policy_id] = spec

    def list_policies(self, *, active_only: bool = True) -> list[GuardrailPolicySpec]:
        """Return registered policy specs in deterministic order."""
        items = list(self._policies.values())
        if active_only:
            items = [p for p in items if p.is_active]
        return sorted(items, key=lambda p: p.policy_id)

    def get(self, policy_id: str) -> GuardrailPolicySpec | None:
        """Fetch a single registered policy specification."""
        return self._policies.get(policy_id)
