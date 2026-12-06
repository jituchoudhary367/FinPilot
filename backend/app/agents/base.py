"""Abstract BaseResearchAgent contract and versioned agent metadata specification."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.core.orchestration_types import AgentType, OrchestrationFailureCategory
from app.llm.base import LLMProvider
from app.schemas.orchestration import AgentInput, AgentOutput


class AgentExecutionError(Exception):
    """Typed execution exception carrying structured retry/escalation classification."""

    def __init__(
        self,
        message: str,
        *,
        category: OrchestrationFailureCategory,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.category = category
        self.details = details or {}


@dataclass(frozen=True, slots=True)
class AgentSpec:
    """Declarative capability specification stored in the AgentRegistry."""

    agent_name: str
    agent_type: AgentType
    version: str
    description: str
    capabilities: tuple[str, ...] = ()
    allowed_tool_names: tuple[str, ...] = ()
    default_timeout_seconds: float = 30.0
    max_retries: int = 2
    is_restricted_external_tools: bool = False
    is_active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseResearchAgent(ABC):
    """Common execution contract implemented by every specialized or test FinPilot agent."""

    spec: AgentSpec

    def validate_input(self, agent_input: AgentInput) -> AgentInput:
        """Verify workspace binding, identity match, and input contract completeness."""
        if agent_input.agent_type != self.spec.agent_type:
            raise AgentExecutionError(
                f"Agent {self.spec.agent_type} received mismatched input "
                f"for {agent_input.agent_type}",
                category=OrchestrationFailureCategory.VALIDATION_ERROR,
            )
        if agent_input.workspace_id != agent_input.research_context.workspace_id:
            raise AgentExecutionError(
                "Cross-workspace mismatch between AgentInput and ResearchContext",
                category=OrchestrationFailureCategory.AUTHORIZATION_ERROR,
            )
        if self.spec.is_restricted_external_tools and agent_input.mcp_tool_requests:
            raise AgentExecutionError(
                f"Agent {self.spec.agent_type} is prohibited from issuing external MCP tool calls",
                category=OrchestrationFailureCategory.AUTHORIZATION_ERROR,
            )
        return agent_input

    @abstractmethod
    async def execute(
        self,
        agent_input: AgentInput,
        *,
        mcp_bridge: Any | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> AgentOutput:
        """Execute bounded agent reasoning using scoped tools and explicit context."""

    def validate_output(self, agent_output: AgentOutput) -> AgentOutput:
        """Ensure output obeys AgentOutput invariants and cannot fabricate missing data."""
        if agent_output.agent_type != self.spec.agent_type:
            raise AgentExecutionError(
                f"Output agent_type {agent_output.agent_type} does not match "
                f"{self.spec.agent_type}",
                category=OrchestrationFailureCategory.VALIDATION_ERROR,
            )
        if not agent_output.summary.strip():
            raise AgentExecutionError(
                "Agent output summary must not be blank",
                category=OrchestrationFailureCategory.VALIDATION_ERROR,
            )
        return AgentOutput.model_validate(agent_output.model_dump())

    def get_execution_metadata(
        self,
        agent_input: AgentInput,
        agent_output: AgentOutput | None = None,
    ) -> dict[str, Any]:
        """Return safe structured metadata recorded on AgentExecution traces."""
        return {
            "agent_name": self.spec.agent_name,
            "agent_type": str(self.spec.agent_type),
            "agent_version": self.spec.version,
            "task_key": agent_input.task_key,
            "attempt_number": agent_input.attempt_number,
            "correlation_id": agent_input.correlation_id,
            "upstream_keys": sorted(agent_input.upstream_outputs.keys()),
            "tool_calls_count": len(agent_output.tool_calls) if agent_output else 0,
            "is_restricted_external_tools": self.spec.is_restricted_external_tools,
        }
