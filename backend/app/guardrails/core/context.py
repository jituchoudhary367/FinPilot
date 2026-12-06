"""Execution context passed across input, runtime, and output guardrail checks."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.orchestration_types import AgentType, ResearchCategory


class GuardrailContext(BaseModel):
    """Workspace-scoped context supplying authorization, targets, and provenance metadata."""

    workspace_id: UUID
    user_id: UUID | None = None
    research_id: UUID | None = None
    agent_execution_id: UUID | None = None
    agent_type: AgentType | str | None = None
    research_category: ResearchCategory | str | None = None
    allowed_tool_names: tuple[str, ...] = ()
    is_restricted_external_tools: bool = False
    workspace_owned_evidence_ids: set[UUID] = Field(default_factory=set)
    workspace_owned_calculation_ids: set[UUID] = Field(default_factory=set)
    research_scoped_evidence_ids: set[UUID] = Field(default_factory=set)
    extra: dict[str, Any] = Field(default_factory=dict)
