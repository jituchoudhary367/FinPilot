"""Controlled enumerations for Phase 6 agent runtime and multi-agent orchestration."""

from enum import StrEnum


class AgentType(StrEnum):
    """Canonical specialized agent roles and runtime test stubs."""

    MARKET_RESEARCH = "market_research"
    FINANCIAL_STATEMENT = "financial_statement"
    RISK_ANALYSIS = "risk_analysis"
    PORTFOLIO_ANALYSIS = "portfolio_analysis"
    ECONOMIC_RESEARCH = "economic_research"
    INVESTMENT_COMMITTEE = "investment_committee"
    TEST_STUB = "test_stub"


class ResearchCategory(StrEnum):
    """Supported research workflow routing categories."""

    COMPANY_RESEARCH = "company_research"
    FINANCIAL_PERFORMANCE = "financial_performance"
    RISK_ANALYSIS = "risk_analysis"
    PORTFOLIO_ANALYSIS = "portfolio_analysis"
    MACROECONOMIC_RESEARCH = "macroeconomic_research"
    COMPREHENSIVE_INVESTMENT_RESEARCH = "comprehensive_investment_research"


class ResearchWorkflowStatus(StrEnum):
    """Explicit lifecycle states for a research workflow execution."""

    CREATED = "created"
    VALIDATING = "validating"
    PLANNING = "planning"
    QUEUED = "queued"
    RUNNING = "running"
    COLLECTING_RESULTS = "collecting_results"
    VALIDATING_EVIDENCE = "validating_evidence"
    SYNTHESIZING = "synthesizing"
    EVALUATING = "evaluating"
    REVIEW_REQUIRED = "review_required"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentExecutionStatus(StrEnum):
    """Explicit lifecycle states for an individual agent task execution."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    SUCCEEDED_WITH_WARNINGS = "succeeded_with_warnings"
    FAILED = "failed"
    RETRYING = "retrying"
    BLOCKED = "blocked"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


class OrchestrationFailureCategory(StrEnum):
    """Structured failure classification for retry and escalation decisions."""

    VALIDATION_ERROR = "validation_error"
    AUTHORIZATION_ERROR = "authorization_error"
    TOOL_EXECUTION_ERROR = "tool_execution_error"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"
    INTERNAL_ERROR = "internal_error"
    DEPENDENCY_FAILED = "dependency_failed"
    RESOURCE_LIMIT_EXCEEDED = "resource_limit_exceeded"
    CANCELLED = "cancelled"


class DependencyType(StrEnum):
    """Dependency strictness between upstream and downstream workflow tasks."""

    REQUIRED = "required"
    OPTIONAL = "optional"


class PlanSelectionStatus(StrEnum):
    """Agent inclusion outcome recorded in a workflow plan."""

    SELECTED = "selected"
    SKIPPED = "skipped"


RETRYABLE_FAILURE_CATEGORIES: frozenset[OrchestrationFailureCategory] = frozenset(
    {
        OrchestrationFailureCategory.TOOL_EXECUTION_ERROR,
        OrchestrationFailureCategory.PROVIDER_UNAVAILABLE,
        OrchestrationFailureCategory.RATE_LIMITED,
        OrchestrationFailureCategory.TIMEOUT,
    }
)

TERMINAL_WORKFLOW_STATUSES: frozenset[ResearchWorkflowStatus] = frozenset(
    {
        ResearchWorkflowStatus.APPROVED,
        ResearchWorkflowStatus.REJECTED,
        ResearchWorkflowStatus.COMPLETED,
        ResearchWorkflowStatus.PARTIALLY_COMPLETED,
        ResearchWorkflowStatus.FAILED,
        ResearchWorkflowStatus.CANCELLED,
    }
)

TERMINAL_AGENT_STATUSES: frozenset[AgentExecutionStatus] = frozenset(
    {
        AgentExecutionStatus.SUCCEEDED,
        AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS,
        AgentExecutionStatus.FAILED,
        AgentExecutionStatus.BLOCKED,
        AgentExecutionStatus.SKIPPED,
        AgentExecutionStatus.CANCELLED,
        AgentExecutionStatus.TIMED_OUT,
    }
)
