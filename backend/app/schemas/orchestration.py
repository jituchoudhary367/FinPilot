"""Pydantic schemas and strict runtime contracts for FinPilot multi-agent orchestration."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.orchestration_types import (
    AgentExecutionStatus,
    AgentType,
    DependencyType,
    OrchestrationFailureCategory,
    PlanSelectionStatus,
    ResearchCategory,
    ResearchWorkflowStatus,
)

SENSITIVE_KEY_MARKERS: tuple[str, ...] = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "credential",
    "authorization",
    "cookie",
    "private_key",
    "encryption_key",
)


def scrub_sensitive_data(value: Any) -> Any:
    """Recursively redact sensitive fields before persistence, logging, or context sharing."""
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if any(marker in key_lower for marker in SENSITIVE_KEY_MARKERS):
                cleaned[str(k)] = "[REDACTED]"
            else:
                cleaned[str(k)] = scrub_sensitive_data(v)
        return cleaned
    if isinstance(value, list):
        return [scrub_sensitive_data(item) for item in value]
    return value


class ExecutionBudget(BaseModel):
    """Explicit execution safeguards bounded per research workflow run."""

    model_config = ConfigDict(frozen=True)

    max_steps: int = Field(default=25, ge=1, le=200)
    max_duration_seconds: float = Field(default=180.0, gt=0, le=3600.0)
    max_cost_usd: float = Field(default=5.0, ge=0.0, le=1000.0)
    max_concurrency: int = Field(default=4, ge=1, le=32)


class EvidenceReference(BaseModel):
    """Typed provenance link carried inside structured agent outputs."""

    evidence_id: UUID | None = None
    source_id: UUID | None = None
    calculation_id: UUID | None = None
    mcp_execution_id: UUID | None = None
    reference_type: str = Field(min_length=2, max_length=40)
    description: str = Field(min_length=1, max_length=500)
    trust_tier: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentFinding(BaseModel):
    """Single structured analytical finding distinguished from assumptions and limitations."""

    finding_id: str | None = None
    research_id: UUID | None = None
    agent_id: str | None = None
    title: str = Field(min_length=1, max_length=200)
    statement: str = Field(min_length=1, max_length=2000)
    finding_type: str = Field(default="observation", max_length=48)
    claim_type: str = Field(default="interpretation", max_length=40)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    evidence_refs: list[UUID] = Field(default_factory=list)
    metric_refs: list[UUID] = Field(default_factory=list)
    calculation_refs: list[UUID] = Field(default_factory=list)
    reporting_period: str | None = None
    source_publication_date: str | None = None
    retrieval_timestamp: str | None = None
    rationale: str | None = None
    limitations: list[str] = Field(default_factory=list)


class ResearchContext(BaseModel):
    """Immutable workspace-scoped context snapshot passed to specialized agents."""

    model_config = ConfigDict(frozen=True)

    workspace_id: UUID
    run_id: UUID
    correlation_id: str
    context_version: int = Field(default=1, ge=1)
    initiated_by_user_id: UUID
    query: str = Field(min_length=3, max_length=4000)
    research_category: ResearchCategory
    target_company_id: UUID | None = None
    target_portfolio_id: UUID | None = None
    tickers: tuple[str, ...] = ()
    parameters: dict[str, Any] = Field(default_factory=dict)
    evidence_ids: tuple[UUID, ...] = ()
    calculation_ids: tuple[UUID, ...] = ()
    execution_budget: ExecutionBudget = Field(default_factory=ExecutionBudget)

    @field_validator("parameters", mode="before")
    @classmethod
    def sanitize_parameters(cls, value: Any) -> dict[str, Any]:
        """Scrub sensitive keys from context parameters."""
        if not value:
            return {}
        if not isinstance(value, dict):
            raise ValueError("parameters must be an object")
        return scrub_sensitive_data(value)


class UpstreamOutputSummary(BaseModel):
    """Safe, workspace-scoped summary passed from completed upstream agents."""

    task_key: str
    agent_type: str
    agent_version: str
    status: AgentExecutionStatus
    summary: str
    findings: list[AgentFinding] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    confidence_score: float = Field(ge=0.0, le=1.0)
    evidence_ids: list[UUID] = Field(default_factory=list)
    calculation_ids: list[UUID] = Field(default_factory=list)
    evidence_refs: list[EvidenceReference] = Field(default_factory=list)
    domain_analysis: dict[str, Any] = Field(default_factory=dict)


class AgentInput(BaseModel):
    """Standard validated input envelope received by every BaseResearchAgent."""

    workspace_id: UUID
    run_id: UUID
    execution_id: UUID
    task_id: UUID
    attempt_number: int = Field(ge=1)
    correlation_id: str
    task_key: str = Field(min_length=1, max_length=120)
    agent_type: AgentType
    agent_version: str
    research_context: ResearchContext
    upstream_outputs: dict[str, UpstreamOutputSummary] = Field(default_factory=dict)
    allowed_tools: list[str] = Field(default_factory=list)
    timeout_seconds: float = Field(default=30.0, gt=0)
    input_parameters: dict[str, Any] = Field(default_factory=dict)
    mcp_tool_requests: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("input_parameters", mode="before")
    @classmethod
    def sanitize_input_parameters(cls, value: Any) -> dict[str, Any]:
        """Scrub any accidental credentials from input parameters."""
        if not value:
            return {}
        if not isinstance(value, dict):
            raise ValueError("input_parameters must be an object")
        return scrub_sensitive_data(value)


class AgentOutput(BaseModel):
    """Standard validated output contract produced by every agent execution."""

    agent_name: str = Field(min_length=1, max_length=120)
    agent_type: AgentType
    agent_version: str
    output_schema_version: str = "1.0.0"
    status: AgentExecutionStatus = AgentExecutionStatus.SUCCEEDED
    summary: str = Field(min_length=1, max_length=4000)
    findings: list[AgentFinding] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    evidence_refs: list[EvidenceReference] = Field(default_factory=list)
    calculation_refs: list[UUID] = Field(default_factory=list)
    confidence_score: float = Field(default=0.7, ge=0.0, le=1.0)
    confidence_rationale: str = Field(min_length=1, max_length=1000)
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    llm_usage: dict[str, Any] = Field(default_factory=dict)
    domain_analysis: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("metadata", mode="before")
    @classmethod
    def sanitize_metadata(cls, value: Any) -> dict[str, Any]:
        """Ensure output metadata cannot carry sensitive fields."""
        if not value:
            return {}
        if not isinstance(value, dict):
            raise ValueError("metadata must be an object")
        return scrub_sensitive_data(value)


class PlannedDependencyEdge(BaseModel):
    """Directed edge in a planned workflow DAG."""

    upstream_task_key: str
    downstream_task_key: str
    dependency_type: DependencyType = DependencyType.REQUIRED


class PlannedTaskNode(BaseModel):
    """Planned task specification inside a WorkflowPlan."""

    task_key: str
    agent_type: AgentType
    agent_version: str = "1.0.0"
    is_optional: bool = False
    priority: int = 100
    max_retries: int = Field(default=2, ge=0, le=10)
    timeout_seconds: float = Field(default=30.0, gt=0, le=600.0)
    task_config: dict[str, Any] = Field(default_factory=dict)


class AgentSelectionDecision(BaseModel):
    """Explicit planning rationale explaining why an agent was selected or skipped."""

    agent_type: AgentType
    status: PlanSelectionStatus
    reason: str


class ProposedWorkflowPlan(BaseModel):
    """Optional caller/LLM-proposed plan subject to strict deterministic validation."""

    tasks: list[PlannedTaskNode] = Field(min_length=1, max_length=50)
    dependencies: list[PlannedDependencyEdge] = Field(default_factory=list)


class ResearchRunCreateRequest(BaseModel):
    """Request payload to create and plan/execute a workspace-scoped research workflow run."""

    title: str | None = Field(default=None, min_length=2, max_length=200)
    query: str = Field(min_length=3, max_length=4000)
    research_category: ResearchCategory | None = None
    target_company_id: UUID | None = None
    target_portfolio_id: UUID | None = None
    parent_run_id: UUID | None = None
    tickers: list[str] = Field(default_factory=list, max_length=20)
    parameters: dict[str, Any] = Field(default_factory=dict)
    evidence_ids: list[UUID] = Field(default_factory=list, max_length=100)
    calculation_ids: list[UUID] = Field(default_factory=list, max_length=100)
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=160)
    execute_immediately: bool = True
    dispatch_to_celery: bool = False
    proposed_plan: ProposedWorkflowPlan | None = None
    budget: ExecutionBudget | None = None


class CancelResearchRequest(BaseModel):
    """Optional reason when cancelling an active research workflow."""

    reason: str = Field(default="Cancelled by workspace user", min_length=1, max_length=500)


class AgentRegistrationCreateRequest(BaseModel):
    """Schema to register or update an agent version inside the platform registry."""

    agent_name: str = Field(min_length=2, max_length=120)
    agent_type: AgentType
    version: str = Field(min_length=1, max_length=32)
    description: str = Field(min_length=3, max_length=2000)
    capabilities: list[str] = Field(default_factory=list)
    allowed_tool_names: list[str] = Field(default_factory=list)
    default_timeout_seconds: float = Field(default=30.0, gt=0, le=600.0)
    max_retries: int = Field(default=2, ge=0, le=10)
    is_restricted_external_tools: bool = False


class AgentRegistrationResponse(BaseModel):
    """Serialized registered agent metadata returned by GET /agents."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_name: str
    agent_type: str
    version: str
    description: str
    capabilities: list[str]
    allowed_tool_names: list[str]
    required_input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    default_timeout_seconds: float
    max_retries: int
    is_restricted_external_tools: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class WorkflowPlanResponse(BaseModel):
    """Serialized workflow plan with selection rationale and DAG topology."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID
    plan_version: int
    research_category: str
    planner_mode: str
    selected_agents: list[str]
    skipped_agents: list[str]
    selection_rationale: dict[str, Any]
    dag_definition: dict[str, Any]
    validation_status: str
    created_by: UUID
    created_at: datetime


class WorkflowTaskResponse(BaseModel):
    """Serialized workflow task node status."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    execution_id: UUID
    run_id: UUID
    task_key: str
    agent_registration_id: UUID | None
    agent_type: str
    agent_version: str
    status: str
    is_optional: bool
    attempt_count: int
    max_retries: int
    timeout_seconds: float
    priority: int
    celery_task_id: str | None
    last_error_category: str | None
    last_error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class WorkflowDependencyResponse(BaseModel):
    """Serialized DAG dependency edge."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    execution_id: UUID
    upstream_task_id: UUID
    downstream_task_id: UUID
    dependency_type: str
    created_at: datetime


class AgentExecutionResponse(BaseModel):
    """Serialized per-attempt agent execution record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID
    execution_id: UUID
    task_id: UUID
    agent_registration_id: UUID | None
    agent_type: str
    agent_version: str
    attempt_number: int
    status: str
    idempotency_key: str
    execution_metadata: dict[str, Any]
    failure_category: str | None
    error_message: str | None
    retry_scheduled: bool
    duration_ms: int | None
    celery_task_id: str | None
    worker_id: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AgentOutputResponse(BaseModel):
    """Serialized validated output artifact for an agent attempt."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID
    execution_id: UUID
    task_id: UUID
    agent_execution_id: UUID
    agent_type: str
    agent_version: str
    output_schema_version: str
    summary: str
    findings: list[dict[str, Any]]
    assumptions: list[str]
    limitations: list[str]
    unresolved_questions: list[str]
    evidence_refs: list[dict[str, Any]]
    calculation_refs: list[str]
    confidence_score: float
    confidence_rationale: str
    validation_status: str
    validation_warnings: list[str]
    validation_errors: list[str]
    created_at: datetime


class WorkflowEventResponse(BaseModel):
    """Serialized state transition or orchestration trace event."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID
    execution_id: UUID | None
    task_id: UUID | None
    agent_execution_id: UUID | None
    event_type: str
    from_state: str | None
    to_state: str | None
    actor_type: str
    actor_id: str | None
    correlation_id: str
    payload: dict[str, Any]
    created_at: datetime


class ExecutionCheckpointResponse(BaseModel):
    """Serialized durable checkpoint record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID
    execution_id: UUID
    checkpoint_sequence: int
    workflow_status: str
    completed_task_keys: list[str]
    failed_task_keys: list[str]
    skipped_task_keys: list[str]
    pending_task_keys: list[str]
    state_snapshot: dict[str, Any]
    created_at: datetime


class LLMExecutionResponse(BaseModel):
    """Serialized LLM invocation telemetry record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID | None
    agent_execution_id: UUID | None
    provider: str
    model: str
    prompt_template_version: str
    fallback_used: bool
    fallback_from_provider: str | None
    fallback_from_model: str | None
    status: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: Decimal
    latency_ms: int
    error_message: str | None
    created_at: datetime


class WorkflowExecutionResponse(BaseModel):
    """Serialized workflow execution status summary."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID
    plan_id: UUID
    status: str
    scheduler_config: dict[str, Any]
    max_concurrency: int
    active_step_count: int
    total_steps: int
    completed_steps: int
    failed_steps: int
    skipped_steps: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cost_usd: Decimal
    correlation_id: str
    started_at: datetime | None
    completed_at: datetime | None
    deadline_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ResearchRunResponse(BaseModel):
    """Top-level research run summary response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    created_by: UUID
    idempotency_key: str
    title: str | None = None
    is_archived: bool = False
    parent_run_id: UUID | None = None
    query: str
    research_category: str
    status: ResearchWorkflowStatus | str
    qa_status: str | None = None
    latest_report_id: UUID | None = None
    latest_report_version: int | None = None
    target_company_id: UUID | None
    target_portfolio_id: UUID | None
    context_version: int
    research_context: dict[str, Any]
    execution_budget: dict[str, Any]
    error_category: OrchestrationFailureCategory | str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    cancelled_by: UUID | None
    created_at: datetime
    updated_at: datetime


class ResearchRunDetailResponse(BaseModel):
    """Full inspectable workflow state including plan, tasks, outputs, and events."""

    run: ResearchRunResponse
    plan: WorkflowPlanResponse | None = None
    execution: WorkflowExecutionResponse | None = None
    tasks: list[WorkflowTaskResponse] = Field(default_factory=list)
    dependencies: list[WorkflowDependencyResponse] = Field(default_factory=list)
    agent_executions: list[AgentExecutionResponse] = Field(default_factory=list)
    outputs: list[AgentOutputResponse] = Field(default_factory=list)
    events: list[WorkflowEventResponse] = Field(default_factory=list)
    checkpoints: list[ExecutionCheckpointResponse] = Field(default_factory=list)


class WorkflowGraphResponse(BaseModel):
    """Inspectable DAG graph view for a research workflow run."""

    run_id: UUID
    execution_id: UUID | None
    workflow_status: str
    nodes: list[WorkflowTaskResponse]
    edges: list[WorkflowDependencyResponse]
    topological_order: list[str]
    execution_batches: list[list[str]]
