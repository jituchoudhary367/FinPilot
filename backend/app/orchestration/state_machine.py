"""Explicit workflow and agent state machines rejecting illegal transitions."""

from app.core.orchestration_types import (
    AgentExecutionStatus,
    ResearchWorkflowStatus,
)


class InvalidStateTransitionError(ValueError):
    """Raised when code attempts an illegal workflow or agent state transition."""

    def __init__(self, entity: str, from_state: str, to_state: str) -> None:
        super().__init__(f"Illegal {entity} transition: {from_state!r} -> {to_state!r}")
        self.entity = entity
        self.from_state = from_state
        self.to_state = to_state


WORKFLOW_TRANSITIONS: dict[ResearchWorkflowStatus, frozenset[ResearchWorkflowStatus]] = {
    ResearchWorkflowStatus.CREATED: frozenset(
        {
            ResearchWorkflowStatus.VALIDATING,
            ResearchWorkflowStatus.CANCELLED,
            ResearchWorkflowStatus.FAILED,
        }
    ),
    ResearchWorkflowStatus.VALIDATING: frozenset(
        {
            ResearchWorkflowStatus.PLANNING,
            ResearchWorkflowStatus.FAILED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.PLANNING: frozenset(
        {
            ResearchWorkflowStatus.QUEUED,
            ResearchWorkflowStatus.FAILED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.QUEUED: frozenset(
        {
            ResearchWorkflowStatus.RUNNING,
            ResearchWorkflowStatus.FAILED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.RUNNING: frozenset(
        {
            ResearchWorkflowStatus.COLLECTING_RESULTS,
            ResearchWorkflowStatus.PARTIALLY_COMPLETED,
            ResearchWorkflowStatus.COMPLETED,
            ResearchWorkflowStatus.FAILED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.COLLECTING_RESULTS: frozenset(
        {
            ResearchWorkflowStatus.VALIDATING_EVIDENCE,
            ResearchWorkflowStatus.PARTIALLY_COMPLETED,
            ResearchWorkflowStatus.FAILED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.VALIDATING_EVIDENCE: frozenset(
        {
            ResearchWorkflowStatus.SYNTHESIZING,
            ResearchWorkflowStatus.EVALUATING,
            ResearchWorkflowStatus.COMPLETED,
            ResearchWorkflowStatus.PARTIALLY_COMPLETED,
            ResearchWorkflowStatus.REVIEW_REQUIRED,
            ResearchWorkflowStatus.FAILED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.SYNTHESIZING: frozenset(
        {
            ResearchWorkflowStatus.EVALUATING,
            ResearchWorkflowStatus.COMPLETED,
            ResearchWorkflowStatus.PARTIALLY_COMPLETED,
            ResearchWorkflowStatus.REVIEW_REQUIRED,
            ResearchWorkflowStatus.FAILED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.EVALUATING: frozenset(
        {
            ResearchWorkflowStatus.REVIEW_REQUIRED,
            ResearchWorkflowStatus.APPROVED,
            ResearchWorkflowStatus.REJECTED,
            ResearchWorkflowStatus.COMPLETED,
            ResearchWorkflowStatus.PARTIALLY_COMPLETED,
            ResearchWorkflowStatus.FAILED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.REVIEW_REQUIRED: frozenset(
        {
            ResearchWorkflowStatus.APPROVED,
            ResearchWorkflowStatus.REJECTED,
            ResearchWorkflowStatus.CANCELLED,
        }
    ),
    ResearchWorkflowStatus.APPROVED: frozenset({ResearchWorkflowStatus.COMPLETED}),
    ResearchWorkflowStatus.REJECTED: frozenset(),
    ResearchWorkflowStatus.COMPLETED: frozenset(),
    ResearchWorkflowStatus.PARTIALLY_COMPLETED: frozenset(),
    ResearchWorkflowStatus.FAILED: frozenset(),
    ResearchWorkflowStatus.CANCELLED: frozenset(),
}

AGENT_TRANSITIONS: dict[AgentExecutionStatus, frozenset[AgentExecutionStatus]] = {
    AgentExecutionStatus.PENDING: frozenset(
        {
            AgentExecutionStatus.QUEUED,
            AgentExecutionStatus.BLOCKED,
            AgentExecutionStatus.SKIPPED,
            AgentExecutionStatus.CANCELLED,
        }
    ),
    AgentExecutionStatus.QUEUED: frozenset(
        {
            AgentExecutionStatus.RUNNING,
            AgentExecutionStatus.BLOCKED,
            AgentExecutionStatus.SKIPPED,
            AgentExecutionStatus.CANCELLED,
            AgentExecutionStatus.FAILED,
        }
    ),
    AgentExecutionStatus.RUNNING: frozenset(
        {
            AgentExecutionStatus.SUCCEEDED,
            AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS,
            AgentExecutionStatus.FAILED,
            AgentExecutionStatus.RETRYING,
            AgentExecutionStatus.TIMED_OUT,
            AgentExecutionStatus.CANCELLED,
        }
    ),
    AgentExecutionStatus.RETRYING: frozenset(
        {
            AgentExecutionStatus.QUEUED,
            AgentExecutionStatus.RUNNING,
            AgentExecutionStatus.FAILED,
            AgentExecutionStatus.CANCELLED,
            AgentExecutionStatus.TIMED_OUT,
        }
    ),
    AgentExecutionStatus.TIMED_OUT: frozenset(
        {
            AgentExecutionStatus.RETRYING,
            AgentExecutionStatus.FAILED,
            AgentExecutionStatus.CANCELLED,
        }
    ),
    AgentExecutionStatus.SUCCEEDED: frozenset(),
    AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS: frozenset(),
    AgentExecutionStatus.FAILED: frozenset(),
    AgentExecutionStatus.BLOCKED: frozenset(),
    AgentExecutionStatus.SKIPPED: frozenset(),
    AgentExecutionStatus.CANCELLED: frozenset(),
}


def assert_workflow_transition(
    from_state: ResearchWorkflowStatus | str,
    to_state: ResearchWorkflowStatus | str,
) -> ResearchWorkflowStatus:
    """Validate a ResearchWorkflowStatus transition and return the target enum."""
    src = ResearchWorkflowStatus(from_state)
    dst = ResearchWorkflowStatus(to_state)
    allowed = WORKFLOW_TRANSITIONS.get(src, frozenset())
    if dst not in allowed:
        raise InvalidStateTransitionError("workflow", str(src), str(dst))
    return dst


def assert_agent_transition(
    from_state: AgentExecutionStatus | str,
    to_state: AgentExecutionStatus | str,
) -> AgentExecutionStatus:
    """Validate an AgentExecutionStatus transition and return the target enum."""
    src = AgentExecutionStatus(from_state)
    dst = AgentExecutionStatus(to_state)
    allowed = AGENT_TRANSITIONS.get(src, frozenset())
    if dst not in allowed:
        raise InvalidStateTransitionError("agent_execution", str(src), str(dst))
    return dst
