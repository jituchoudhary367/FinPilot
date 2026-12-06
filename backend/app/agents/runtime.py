"""Common AgentRuntime executing BaseResearchAgent instances with strict safeguards."""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from app.agents.base import AgentExecutionError, BaseResearchAgent
from app.agents.mcp_bridge import AgentMCPBridge
from app.core.orchestration_types import (
    AgentExecutionStatus,
    OrchestrationFailureCategory,
)
from app.llm.base import LLMError, LLMProvider
from app.schemas.orchestration import AgentInput, AgentOutput


@dataclass(slots=True)
class AgentRuntimeOutcome:
    """Normalized execution result emitted by AgentRuntime."""

    status: AgentExecutionStatus
    output: AgentOutput | None = None
    failure_category: OrchestrationFailureCategory | None = None
    error_message: str | None = None
    duration_ms: int = 0
    execution_metadata: dict[str, Any] = field(default_factory=dict)


class AgentRuntime:
    """Enforces input validation, timeout guards, error classification, and output validation."""

    async def execute_agent(
        self,
        agent: BaseResearchAgent,
        agent_input: AgentInput,
        *,
        mcp_bridge: AgentMCPBridge | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> AgentRuntimeOutcome:
        """Run an agent attempt cleanly within bounded timeout and validation guards."""
        started = time.perf_counter()
        metadata = agent.get_execution_metadata(agent_input)

        try:
            validated_input = agent.validate_input(agent_input)
        except (AgentExecutionError, ValidationError) as exc:
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            category = (
                exc.category
                if isinstance(exc, AgentExecutionError)
                else OrchestrationFailureCategory.VALIDATION_ERROR
            )
            return AgentRuntimeOutcome(
                status=AgentExecutionStatus.FAILED,
                failure_category=category,
                error_message=str(exc),
                duration_ms=elapsed_ms,
                execution_metadata=metadata,
            )

        try:
            raw_output = await asyncio.wait_for(
                agent.execute(
                    validated_input,
                    mcp_bridge=mcp_bridge,
                    llm_provider=llm_provider,
                ),
                timeout=validated_input.timeout_seconds,
            )
            validated_output = agent.validate_output(raw_output)
        except TimeoutError:
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            return AgentRuntimeOutcome(
                status=AgentExecutionStatus.TIMED_OUT,
                failure_category=OrchestrationFailureCategory.TIMEOUT,
                error_message=(
                    f"Agent {agent.spec.agent_type} timed out after "
                    f"{validated_input.timeout_seconds}s"
                ),
                duration_ms=elapsed_ms,
                execution_metadata=metadata,
            )
        except asyncio.CancelledError:
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            return AgentRuntimeOutcome(
                status=AgentExecutionStatus.CANCELLED,
                failure_category=OrchestrationFailureCategory.CANCELLED,
                error_message=f"Agent {agent.spec.agent_type} was cancelled",
                duration_ms=elapsed_ms,
                execution_metadata=metadata,
            )
        except LLMError as exc:
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            final_status = (
                AgentExecutionStatus.TIMED_OUT
                if exc.category == OrchestrationFailureCategory.TIMEOUT
                else AgentExecutionStatus.FAILED
            )
            return AgentRuntimeOutcome(
                status=final_status,
                failure_category=exc.category,
                error_message=exc.message,
                duration_ms=elapsed_ms,
                execution_metadata=metadata,
            )
        except AgentExecutionError as exc:
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            final_status = (
                AgentExecutionStatus.TIMED_OUT
                if exc.category == OrchestrationFailureCategory.TIMEOUT
                else AgentExecutionStatus.FAILED
            )
            return AgentRuntimeOutcome(
                status=final_status,
                failure_category=exc.category,
                error_message=exc.message,
                duration_ms=elapsed_ms,
                execution_metadata=metadata,
            )
        except ValidationError as exc:
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            return AgentRuntimeOutcome(
                status=AgentExecutionStatus.FAILED,
                failure_category=OrchestrationFailureCategory.VALIDATION_ERROR,
                error_message=f"Output validation error: {exc}",
                duration_ms=elapsed_ms,
                execution_metadata=metadata,
            )
        except Exception as exc:  # noqa: BLE001
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            return AgentRuntimeOutcome(
                status=AgentExecutionStatus.FAILED,
                failure_category=OrchestrationFailureCategory.INTERNAL_ERROR,
                error_message=f"Unexpected agent runtime failure: {exc}",
                duration_ms=elapsed_ms,
                execution_metadata=metadata,
            )

        elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
        final_metadata = agent.get_execution_metadata(validated_input, validated_output)
        return AgentRuntimeOutcome(
            status=validated_output.status,
            output=validated_output,
            duration_ms=elapsed_ms,
            execution_metadata=final_metadata,
        )
