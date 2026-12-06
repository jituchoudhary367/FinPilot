"""Abstract interfaces, structured prompt/result envelopes, and error types for LLMs."""

from abc import ABC, abstractmethod
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from app.core.orchestration_types import OrchestrationFailureCategory


class LLMInvocationStatus(StrEnum):
    """Persisted status values for LLM execution telemetry records."""

    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    VALIDATION_FAILED = "validation_failed"


class LLMError(Exception):
    """Typed failure raised by LLM providers with retry/classification metadata."""

    def __init__(
        self,
        message: str,
        *,
        category: OrchestrationFailureCategory,
        status: LLMInvocationStatus,
        provider: str,
        model: str,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.category = category
        self.status = status
        self.provider = provider
        self.model = model


class LLMUsage(BaseModel):
    """Token and estimated cost telemetry for a single LLM invocation."""

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: Decimal = Field(default=Decimal("0.000000"), ge=Decimal("0"))
    latency_ms: int = Field(default=0, ge=0)


class LLMPromptEnvelope(BaseModel):
    """Structured, versioned prompt input passed to an LLMProvider."""

    system_instructions: str = Field(min_length=1)
    user_prompt: str = Field(min_length=1)
    prompt_template_version: str = Field(default="1.0.0", min_length=1, max_length=32)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, ge=1, le=32768)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMResult[T: BaseModel](BaseModel):
    """Structured LLM response validated against a Pydantic response schema."""

    parsed_output: T
    raw_text: str
    provider: str
    model: str
    prompt_template_version: str
    usage: LLMUsage
    fallback_used: bool = False
    fallback_from_provider: str | None = None
    fallback_from_model: str | None = None


class LLMProvider(ABC):
    """Provider-independent interface for structured financial orchestration LLM calls."""

    provider_name: str
    model_name: str

    @abstractmethod
    async def generate_structured[T: BaseModel](
        self,
        prompt: LLMPromptEnvelope,
        response_model: type[T],
        *,
        timeout_seconds: float = 30.0,
    ) -> LLMResult[T]:
        """Execute a model call and return strictly Pydantic-validated output."""
