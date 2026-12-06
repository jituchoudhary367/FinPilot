"""Specialized Investment Committee Agent (strictly isolated from external MCP tools)."""

from datetime import UTC, datetime
from uuid import UUID

from app.agents.base import AgentSpec
from app.agents.investment_committee.prompts import (
    INVESTMENT_COMMITTEE_PROMPT_VERSION,
    INVESTMENT_COMMITTEE_SYSTEM_PROMPT,
)
from app.agents.investment_committee.schemas import CommitteeClassification
from app.agents.investment_committee.synthesis import synthesize_committee_assessment
from app.agents.mcp_bridge import AgentMCPBridge
from app.agents.shared.base_specialist import SpecializedResearchAgent
from app.agents.shared.data_access import load_evidence_map
from app.agents.shared.findings import ClaimType, build_finding
from app.core.orchestration_types import AgentType
from app.llm.base import LLMProvider
from app.schemas.orchestration import (
    AgentInput,
    AgentOutput,
    EvidenceReference,
)


class InvestmentCommitteeAgent(SpecializedResearchAgent):
    """Synthesizes validated upstream specialist outputs without external MCP tool calls."""

    prompt_version = INVESTMENT_COMMITTEE_PROMPT_VERSION

    def __init__(self, version: str = "1.0.0") -> None:
        self.spec = AgentSpec(
            agent_name="Investment Committee Agent",
            agent_type=AgentType.INVESTMENT_COMMITTEE,
            version=version,
            description=(
                "Synthesizes validated upstream agent findings without direct external "
                "MCP tool calls."
            ),
            capabilities=("cross_agent_synthesis", "decision_memo_drafting"),
            allowed_tool_names=(),
            default_timeout_seconds=45.0,
            max_retries=1,
            is_restricted_external_tools=True,
        )

    async def execute(
        self,
        agent_input: AgentInput,
        *,
        mcp_bridge: AgentMCPBridge | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> AgentOutput:
        directive_out = await self.handle_test_directives(agent_input)
        if directive_out is not None:
            return directive_out

        # validate_input already blocks mcp_tool_requests; guard defensively as well.
        untrusted, warnings = self.scan_untrusted_query(agent_input)
        evidence_refs: list[EvidenceReference] = self.collect_context_evidence_refs(agent_input)

        collected_ev_ids: list[UUID] = list(agent_input.research_context.evidence_ids)
        collected_calc_ids: list[UUID] = list(agent_input.research_context.calculation_ids)
        for up in agent_input.upstream_outputs.values():
            collected_ev_ids.extend(up.evidence_ids)
            collected_calc_ids.extend(up.calculation_ids)
            evidence_refs.extend(up.evidence_refs)

        ev_uuids = list(dict.fromkeys(collected_ev_ids))
        calc_uuids = list(dict.fromkeys(collected_calc_ids))

        validated_db_ids: set[UUID] | None = None
        if mcp_bridge is not None and ev_uuids:
            # Uses internal DB read-only provenance check ONLY; zero external MCP tool invocations!
            ev_meta = await load_evidence_map(
                mcp_bridge.db,
                workspace_id=agent_input.workspace_id,
                evidence_ids=ev_uuids,
            )
            validated_db_ids = set(ev_meta.keys())
            for eid, meta in ev_meta.items():
                evidence_refs.append(
                    EvidenceReference(
                        evidence_id=eid,
                        source_id=meta["source_id"],
                        reference_type="evidence",
                        description=meta["title"]
                        or f"{meta['provider_code']} {meta['evidence_type']}",
                        trust_tier=meta["trust_tier"],
                    )
                )

        report, syn_warnings = synthesize_committee_assessment(
            upstream_outputs=agent_input.upstream_outputs,
            explicit_evidence_ids=list(agent_input.research_context.evidence_ids),
            explicit_calculation_ids=list(agent_input.research_context.calculation_ids),
            validated_db_evidence_ids=validated_db_ids,
        )
        warnings.extend(syn_warnings)

        findings = []
        now_iso = datetime.now(tz=UTC).isoformat()
        cls_val = report.overall_assessment.get("classification")
        findings.append(
            build_finding(
                research_id=agent_input.run_id,
                agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                finding_category="synthesis",
                title=f"Investment Committee Assessment: {cls_val}",
                claim=report.executive_assessment,
                claim_type=ClaimType.INTERPRETATION,
                confidence=0.8
                if cls_val != CommitteeClassification.INSUFFICIENT_INFORMATION
                else 0.4,
                evidence_refs=ev_uuids,
                calculation_refs=calc_uuids,
                retrieval_timestamp=now_iso,
                limitations=report.limitations[:2],
            )
        )
        for idx, conflict in enumerate(report.cross_agent_conflicts[:3]):
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="cross_agent_conflict",
                    title=f"Preserved Cross-Agent Contradiction #{idx + 1}",
                    claim=conflict,
                    claim_type=ClaimType.INTERPRETATION,
                    confidence=0.75,
                    evidence_refs=ev_uuids,
                    retrieval_timestamp=now_iso,
                )
            )

        summary = report.executive_assessment
        llm_narrative, llm_usage = await self.maybe_invoke_llm_interpretation(
            agent_input,
            llm_provider=llm_provider,
            system_instructions=INVESTMENT_COMMITTEE_SYSTEM_PROMPT,
            user_payload={
                "classification": cls_val,
                "bullish": report.bullish_case[:4],
                "bearish": report.bearish_case[:4],
                "conflicts": report.cross_agent_conflicts,
                "completeness": report.research_completeness,
            },
            prompt_version=self.prompt_version,
        )
        if llm_narrative is not None:
            summary = llm_narrative.summary
            report.key_assumptions.extend(llm_narrative.assumptions)
            report.limitations.extend(llm_narrative.limitations)
            report.unresolved_questions.extend(llm_narrative.unresolved_questions)

        report_dict = report.model_dump(mode="json")
        report_dict["evidence_references"] = [e.model_dump(mode="json") for e in evidence_refs]
        conf_score = (
            0.8
            if cls_val != CommitteeClassification.INSUFFICIENT_INFORMATION and ev_uuids
            else 0.55
            if cls_val != CommitteeClassification.INSUFFICIENT_INFORMATION
            else 0.35
        )
        return self.finalize_output(
            summary=summary,
            findings=findings,
            assumptions=report.key_assumptions,
            limitations=report.limitations,
            unresolved_questions=report.unresolved_questions,
            evidence_refs=evidence_refs,
            calculation_refs=calc_uuids,
            confidence_score=conf_score,
            confidence_rationale=(
                "Confidence reflects multi-agent research completeness, unique evidence coverage, "
                "and unresolved cross-agent contradictions."
            ),
            domain_analysis=report_dict,
            tool_calls=[],
            llm_usage=llm_usage,
            warnings=warnings,
            extra_metadata={"untrusted_query_detected": untrusted},
        )
