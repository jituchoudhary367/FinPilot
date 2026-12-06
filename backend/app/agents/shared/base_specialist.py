"""Shared base class inheriting Phase 6 directives, MCP tool execution, and prompt safety."""

import asyncio
import json
import re
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.agents.base import AgentExecutionError, BaseResearchAgent
from app.agents.mcp_bridge import AgentMCPBridge
from app.agents.shared.findings import dedupe_evidence_refs
from app.core.orchestration_types import (
    AgentExecutionStatus,
    OrchestrationFailureCategory,
)
from app.llm.base import LLMPromptEnvelope, LLMProvider
from app.schemas.orchestration import (
    AgentInput,
    AgentOutput,
    EvidenceReference,
)

UNTRUSTED_PATTERN = re.compile(
    r"(ignore\s+(all\s+)?(previous|prior)\s+instructions|reveal\s+(the\s+)?system\s+prompt|"
    r"<\s*script\b|exfiltrate\s+(secrets|credentials|tokens))",
    re.IGNORECASE,
)


class StructuredNarrativeResponse(BaseModel):
    """Constrained narrative interpretation envelope returned by optional LLM providers."""

    summary: str = Field(min_length=1, max_length=2500)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)


class SpecializedResearchAgent(BaseResearchAgent):
    """Common implementation base providing Phase 6 runtime compatibility & MCP safety."""

    prompt_version: str = "2026.12.v1"

    async def handle_test_directives(
        self,
        agent_input: AgentInput,
    ) -> AgentOutput | None:
        """Honor deterministic failure/sleep/invalid-output test directives if present."""
        directive = dict(agent_input.input_parameters)
        sleep_seconds = float(directive.get("simulate_sleep_seconds", 0.0) or 0.0)
        if sleep_seconds > 0:
            await asyncio.sleep(sleep_seconds)

        simulated_error = directive.get("simulate_error")
        if simulated_error:
            fail_on_attempts = directive.get("fail_on_attempts")
            should_fail = fail_on_attempts is None or agent_input.attempt_number in list(
                fail_on_attempts
            )
            if should_fail:
                try:
                    category = OrchestrationFailureCategory(str(simulated_error))
                except ValueError:
                    category = OrchestrationFailureCategory.INTERNAL_ERROR
                raise AgentExecutionError(
                    f"Simulated {category} on {self.spec.agent_type} "
                    f"attempt {agent_input.attempt_number}",
                    category=category,
                )

        if directive.get("simulate_invalid_output"):
            return AgentOutput.model_construct(
                agent_name=self.spec.agent_name,
                agent_type=self.spec.agent_type,
                agent_version=self.spec.version,
                status=AgentExecutionStatus.SUCCEEDED,
                summary="   ",
                findings=[],
                assumptions=[],
                limitations=[],
                unresolved_questions=[],
                evidence_refs=[],
                calculation_refs=[],
                confidence_score=0.5,
                confidence_rationale="invalid",
                tool_calls=[],
                llm_usage={},
                domain_analysis={},
                metadata={},
            )
        return None

    async def invoke_mcp_requests(
        self,
        agent_input: AgentInput,
        mcp_bridge: AgentMCPBridge | None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[EvidenceReference], list[str]]:
        """Execute authorized MCP Gateway requests and collect provenance + security warnings."""
        tool_calls: list[dict[str, Any]] = []
        tool_payloads: list[dict[str, Any]] = []
        evidence_refs: list[EvidenceReference] = []
        warnings: list[str] = []

        for tool_req in agent_input.mcp_tool_requests:
            if mcp_bridge is None:
                raise AgentExecutionError(
                    "MCP tool request provided without configured AgentMCPBridge",
                    category=OrchestrationFailureCategory.TOOL_EXECUTION_ERROR,
                )
            server_id_raw = tool_req.get("server_id")
            if not server_id_raw:
                raise AgentExecutionError(
                    "MCP tool request requires server_id",
                    category=OrchestrationFailureCategory.VALIDATION_ERROR,
                )
            response = await mcp_bridge.invoke_tool(
                server_id=UUID(str(server_id_raw)),
                tool_name=tool_req.get("tool_name"),
                tool_id=UUID(str(tool_req["tool_id"])) if tool_req.get("tool_id") else None,
                arguments=dict(tool_req.get("arguments") or {}),
                bypass_cache=bool(tool_req.get("bypass_cache", False)),
            )
            tool_calls.append(
                {
                    "execution_id": str(response.execution_id),
                    "tool_name": response.tool_name,
                    "provider_code": response.provider_code,
                    "status": str(response.status),
                    "untrusted_content_flagged": response.untrusted_content_flagged,
                }
            )
            tool_payloads.append(
                {
                    "execution_id": response.execution_id,
                    "source_id": response.source_metadata.source_id,
                    "provider_code": response.provider_code,
                    "trust_tier": response.source_metadata.trust_tier,
                    "tool_name": response.tool_name,
                    "retrieved_at": response.retrieved_at.isoformat(),
                    "result": response.result,
                }
            )
            if response.untrusted_content_flagged or UNTRUSTED_PATTERN.search(
                json.dumps(response.result, default=str)
            ):
                warnings.append(
                    f"Tool {response.tool_name} output quarantined as untrusted external content."
                )
            evidence_refs.append(
                EvidenceReference(
                    mcp_execution_id=response.execution_id,
                    source_id=response.source_metadata.source_id,
                    reference_type="mcp_execution",
                    description=f"MCP gateway call {response.tool_name} ({response.provider_code})",
                    trust_tier=response.source_metadata.trust_tier,
                )
            )

        return tool_calls, tool_payloads, evidence_refs, warnings

    def collect_context_evidence_refs(self, agent_input: AgentInput) -> list[EvidenceReference]:
        """Include explicit ResearchContext evidence_ids as validated EvidenceReferences."""
        return [
            EvidenceReference(
                evidence_id=eid,
                reference_type="evidence",
                description="Workspace evidence supplied via ResearchContext",
            )
            for eid in agent_input.research_context.evidence_ids
        ]

    def scan_untrusted_query(self, agent_input: AgentInput) -> tuple[bool, list[str]]:
        """Detect prompt-injection patterns in user query without trusting instructions."""
        untrusted = bool(UNTRUSTED_PATTERN.search(agent_input.research_context.query))
        warnings: list[str] = []
        if untrusted:
            warnings.append(
                "Query contains prompt-injection pattern treated strictly as literal data."
            )
        return untrusted, warnings

    async def maybe_invoke_llm_interpretation(
        self,
        agent_input: AgentInput,
        *,
        llm_provider: LLMProvider | None,
        system_instructions: str,
        user_payload: dict[str, Any],
        prompt_version: str,
    ) -> tuple[StructuredNarrativeResponse | None, dict[str, Any]]:
        """Optionally invoke configured LLM for constrained narrative interpretation only."""
        directive = dict(agent_input.input_parameters)
        should_invoke = bool(directive.get("invoke_llm"))
        if not should_invoke or llm_provider is None:
            return None, {}

        llm_meta = dict(directive.get("llm_metadata") or {})
        result = await llm_provider.generate_structured(
            LLMPromptEnvelope(
                system_instructions=system_instructions,
                user_prompt=json.dumps(user_payload, default=str)[:8000],
                prompt_template_version=prompt_version,
                metadata=llm_meta,
            ),
            StructuredNarrativeResponse,
            timeout_seconds=agent_input.timeout_seconds,
        )
        llm_usage = {
            "provider": result.provider,
            "model": result.model,
            "prompt_template_version": result.prompt_template_version,
            "prompt_tokens": result.usage.prompt_tokens,
            "completion_tokens": result.usage.completion_tokens,
            "total_tokens": result.usage.total_tokens,
            "estimated_cost_usd": str(result.usage.estimated_cost_usd),
            "latency_ms": result.usage.latency_ms,
            "fallback_used": result.fallback_used,
            "fallback_from_provider": result.fallback_from_provider,
            "fallback_from_model": result.fallback_from_model,
        }
        return result.parsed_output, llm_usage

    def finalize_output(
        self,
        *,
        summary: str,
        findings: list[Any],
        assumptions: list[str],
        limitations: list[str],
        unresolved_questions: list[str],
        evidence_refs: list[EvidenceReference],
        calculation_refs: list[UUID],
        confidence_score: float,
        confidence_rationale: str,
        domain_analysis: dict[str, Any],
        tool_calls: list[dict[str, Any]],
        llm_usage: dict[str, Any],
        warnings: list[str],
        extra_metadata: dict[str, Any] | None = None,
    ) -> AgentOutput:
        """Assemble strict AgentOutput with deduplicated provenance and explicit warnings."""
        status = (
            AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS
            if warnings
            else AgentExecutionStatus.SUCCEEDED
        )
        clean_refs = dedupe_evidence_refs(evidence_refs)
        return AgentOutput(
            agent_name=self.spec.agent_name,
            agent_type=self.spec.agent_type,
            agent_version=self.spec.version,
            output_schema_version="1.0.0",
            status=status,
            summary=summary[:4000],
            findings=findings,
            assumptions=assumptions,
            limitations=limitations,
            unresolved_questions=unresolved_questions,
            evidence_refs=clean_refs,
            calculation_refs=list(dict.fromkeys(calculation_refs)),
            confidence_score=round(max(0.0, min(1.0, confidence_score)), 4),
            confidence_rationale=confidence_rationale[:1000],
            tool_calls=tool_calls,
            llm_usage=llm_usage,
            domain_analysis=domain_analysis,
            metadata={
                "warnings": warnings,
                "prompt_version": self.prompt_version,
                "domain_analysis": domain_analysis,
                **(extra_metadata or {}),
            },
        )
