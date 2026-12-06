"""Phase 6 unit tests for AgentRuntime, AgentRegistry, WorkflowPlanner, StateMachine & DAG."""

import asyncio
import time
from uuid import uuid4

import pytest

from app.agents.registry import build_default_agent_registry
from app.agents.runtime import AgentRuntime
from app.core.orchestration_types import (
    AgentExecutionStatus,
    AgentType,
    DependencyType,
    OrchestrationFailureCategory,
    PlanSelectionStatus,
    ResearchCategory,
    ResearchWorkflowStatus,
)
from app.orchestration.dag import DAGValidationError, WorkflowDAG
from app.orchestration.planner import WorkflowPlanner
from app.orchestration.scheduler import ExecutionScheduler
from app.orchestration.state_machine import (
    InvalidStateTransitionError,
    assert_agent_transition,
    assert_workflow_transition,
)
from app.schemas.orchestration import (
    AgentInput,
    ExecutionBudget,
    PlannedDependencyEdge,
    PlannedTaskNode,
    ProposedWorkflowPlan,
    ResearchContext,
    ResearchRunCreateRequest,
)


def _sample_context(*, workspace_id=None, query="Analyze Apple performance", parameters=None):
    ws_id = workspace_id or uuid4()
    return ResearchContext(
        workspace_id=ws_id,
        run_id=uuid4(),
        correlation_id="corr-test-1",
        context_version=1,
        initiated_by_user_id=uuid4(),
        query=query,
        research_category=ResearchCategory.COMPANY_RESEARCH,
        parameters=parameters or {},
    )


def test_agent_registry_contains_six_specialized_agents_and_rejects_duplicate_version() -> None:
    registry = build_default_agent_registry()
    specs = registry.list_specs()
    types = {s.agent_type for s in specs}
    assert {
        AgentType.MARKET_RESEARCH,
        AgentType.FINANCIAL_STATEMENT,
        AgentType.RISK_ANALYSIS,
        AgentType.PORTFOLIO_ANALYSIS,
        AgentType.ECONOMIC_RESEARCH,
        AgentType.INVESTMENT_COMMITTEE,
    }.issubset(types)

    ic = registry.get(AgentType.INVESTMENT_COMMITTEE, "1.0.0")
    assert ic.spec.is_restricted_external_tools is True
    assert ic.spec.allowed_tool_names == ()

    with pytest.raises(ValueError, match="already registered"):
        registry.register(ic)


async def test_agent_runtime_validates_contracts_handles_timeouts_and_scrubs_secrets() -> None:
    registry = build_default_agent_registry()
    runtime = AgentRuntime()
    agent = registry.get(AgentType.MARKET_RESEARCH)

    ctx = _sample_context(parameters={"api_key": "super-secret-value", "ticker": "AAPL"})
    assert ctx.parameters["api_key"] == "[REDACTED]"

    # Cross-workspace mismatch between AgentInput and ResearchContext must fail AUTHORIZATION_ERROR.
    mismatched_input = AgentInput(
        workspace_id=uuid4(),
        run_id=ctx.run_id,
        execution_id=uuid4(),
        task_id=uuid4(),
        attempt_number=1,
        correlation_id=ctx.correlation_id,
        task_key="market_research",
        agent_type=AgentType.MARKET_RESEARCH,
        agent_version="1.0.0",
        research_context=ctx,
        timeout_seconds=5.0,
    )
    mismatch_outcome = await runtime.execute_agent(agent, mismatched_input)
    assert mismatch_outcome.status == AgentExecutionStatus.FAILED
    assert mismatch_outcome.failure_category == OrchestrationFailureCategory.AUTHORIZATION_ERROR

    # Timeout guard enforces asyncio.wait_for deadline cleanly.
    timeout_input = AgentInput(
        workspace_id=ctx.workspace_id,
        run_id=ctx.run_id,
        execution_id=uuid4(),
        task_id=uuid4(),
        attempt_number=1,
        correlation_id=ctx.correlation_id,
        task_key="market_research",
        agent_type=AgentType.MARKET_RESEARCH,
        agent_version="1.0.0",
        research_context=ctx,
        timeout_seconds=0.05,
        input_parameters={"simulate_sleep_seconds": 0.3},
    )
    timeout_outcome = await runtime.execute_agent(agent, timeout_input)
    assert timeout_outcome.status == AgentExecutionStatus.TIMED_OUT
    assert timeout_outcome.failure_category == OrchestrationFailureCategory.TIMEOUT

    # Invalid output detected cleanly by BaseResearchAgent.validate_output.
    invalid_out_input = AgentInput(
        workspace_id=ctx.workspace_id,
        run_id=ctx.run_id,
        execution_id=uuid4(),
        task_id=uuid4(),
        attempt_number=1,
        correlation_id=ctx.correlation_id,
        task_key="market_research",
        agent_type=AgentType.MARKET_RESEARCH,
        agent_version="1.0.0",
        research_context=ctx,
        timeout_seconds=5.0,
        input_parameters={"simulate_invalid_output": True},
    )
    invalid_outcome = await runtime.execute_agent(agent, invalid_out_input)
    assert invalid_outcome.status == AgentExecutionStatus.FAILED
    assert invalid_outcome.failure_category == OrchestrationFailureCategory.VALIDATION_ERROR

    # Unresolved_questions must be raised instead of claiming absence when no evidence supplied.
    ok_input = AgentInput(
        workspace_id=ctx.workspace_id,
        run_id=ctx.run_id,
        execution_id=uuid4(),
        task_id=uuid4(),
        attempt_number=1,
        correlation_id=ctx.correlation_id,
        task_key="market_research",
        agent_type=AgentType.MARKET_RESEARCH,
        agent_version="1.0.0",
        research_context=ctx,
        timeout_seconds=5.0,
    )
    ok_outcome = await runtime.execute_agent(agent, ok_input)
    assert ok_outcome.status == AgentExecutionStatus.SUCCEEDED
    assert ok_outcome.output is not None
    assert ok_outcome.output.unresolved_questions
    assert ok_outcome.output.assumptions
    assert ok_outcome.output.limitations


def test_workflow_planner_routing_rationale_and_proposal_validation() -> None:
    registry = build_default_agent_registry()
    planner = WorkflowPlanner(registry)
    budget = ExecutionBudget(
        max_steps=10, max_duration_seconds=60.0, max_cost_usd=2.0, max_concurrency=4
    )

    comp_plan = planner.build_plan(
        ResearchRunCreateRequest(
            query="Full comprehensive investment committee analysis for MSFT",
            tickers=["MSFT"],
        ),
        budget=budget,
    )
    assert comp_plan.research_category == ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH
    assert "investment_committee" in comp_plan.selected_agents
    assert "portfolio_analysis" in comp_plan.skipped_agents
    decisions = comp_plan.selection_rationale["decisions"]
    assert any(
        d["agent_type"] == "portfolio_analysis" and d["status"] == PlanSelectionStatus.SKIPPED
        for d in decisions
    )

    # Reject cyclic caller/LLM proposed plan cleanly.
    cyclic_plan = ProposedWorkflowPlan(
        tasks=[
            PlannedTaskNode(task_key="a", agent_type=AgentType.MARKET_RESEARCH),
            PlannedTaskNode(task_key="b", agent_type=AgentType.RISK_ANALYSIS),
        ],
        dependencies=[
            PlannedDependencyEdge(upstream_task_key="a", downstream_task_key="b"),
            PlannedDependencyEdge(upstream_task_key="b", downstream_task_key="a"),
        ],
    )
    with pytest.raises(DAGValidationError, match="cycle"):
        planner.build_plan(
            ResearchRunCreateRequest(query="Cyclic plan test", proposed_plan=cyclic_plan),
            budget=budget,
        )

    # Reject unregistered agent version in proposed plan.
    bad_version_plan = ProposedWorkflowPlan(
        tasks=[
            PlannedTaskNode(
                task_key="a", agent_type=AgentType.MARKET_RESEARCH, agent_version="99.0.0"
            ),
        ],
    )
    with pytest.raises(DAGValidationError, match="unregistered"):
        planner.build_plan(
            ResearchRunCreateRequest(query="Bad version", proposed_plan=bad_version_plan),
            budget=budget,
        )


def test_state_machines_reject_illegal_transitions() -> None:
    assert (
        assert_workflow_transition(
            ResearchWorkflowStatus.CREATED, ResearchWorkflowStatus.VALIDATING
        )
        == ResearchWorkflowStatus.VALIDATING
    )
    with pytest.raises(InvalidStateTransitionError):
        assert_workflow_transition(ResearchWorkflowStatus.CREATED, ResearchWorkflowStatus.COMPLETED)
    with pytest.raises(InvalidStateTransitionError):
        assert_workflow_transition(ResearchWorkflowStatus.COMPLETED, ResearchWorkflowStatus.RUNNING)

    assert (
        assert_agent_transition(AgentExecutionStatus.PENDING, AgentExecutionStatus.QUEUED)
        == AgentExecutionStatus.QUEUED
    )
    with pytest.raises(InvalidStateTransitionError):
        assert_agent_transition(AgentExecutionStatus.SUCCEEDED, AgentExecutionStatus.RUNNING)


def test_dag_cycle_detection_batches_and_dependency_failure_propagation() -> None:
    nodes = [
        PlannedTaskNode(task_key="market", agent_type=AgentType.MARKET_RESEARCH, priority=10),
        PlannedTaskNode(task_key="fin", agent_type=AgentType.FINANCIAL_STATEMENT, priority=10),
        PlannedTaskNode(task_key="risk", agent_type=AgentType.RISK_ANALYSIS, priority=50),
        PlannedTaskNode(task_key="ic", agent_type=AgentType.INVESTMENT_COMMITTEE, priority=90),
    ]
    edges = [
        PlannedDependencyEdge(
            upstream_task_key="market",
            downstream_task_key="risk",
            dependency_type=DependencyType.REQUIRED,
        ),
        PlannedDependencyEdge(
            upstream_task_key="fin",
            downstream_task_key="risk",
            dependency_type=DependencyType.OPTIONAL,
        ),
        PlannedDependencyEdge(
            upstream_task_key="risk",
            downstream_task_key="ic",
            dependency_type=DependencyType.REQUIRED,
        ),
    ]
    dag = WorkflowDAG(nodes, edges)
    assert dag.execution_batches == [["fin", "market"], ["risk"], ["ic"]]

    # If optional `fin` fails while required `market` succeeds, `risk` becomes READY.
    ready, blocked = dag.evaluate_pending_tasks(
        {
            "market": AgentExecutionStatus.SUCCEEDED,
            "fin": AgentExecutionStatus.FAILED,
            "risk": AgentExecutionStatus.PENDING,
            "ic": AgentExecutionStatus.PENDING,
        }
    )
    assert ready == ["risk"]
    assert blocked == []

    # If required `market` fails, `risk` becomes BLOCKED.
    ready2, blocked2 = dag.evaluate_pending_tasks(
        {
            "market": AgentExecutionStatus.FAILED,
            "fin": AgentExecutionStatus.SUCCEEDED,
            "risk": AgentExecutionStatus.PENDING,
            "ic": AgentExecutionStatus.PENDING,
        }
    )
    assert ready2 == []
    assert blocked2 == ["risk"]


async def test_execution_scheduler_parallel_speedup_and_concurrency_cap() -> None:
    scheduler = ExecutionScheduler(max_workspace_concurrency=4, max_global_concurrency=8)
    ws_id = uuid4()

    async def _sleep_task(key: str) -> str:
        await asyncio.sleep(0.12)
        return key

    t0 = time.perf_counter()
    results = await scheduler.run_batch(
        workspace_id=ws_id,
        task_keys=["t1", "t2", "t3"],
        concurrency_limit=3,
        worker_fn=_sleep_task,
    )
    parallel_elapsed = time.perf_counter() - t0
    assert {r.task_key for r in results} == {"t1", "t2", "t3"}
    assert parallel_elapsed < 0.25

    # Concurrency limit=1 serializes execution cleanly.
    t1 = time.perf_counter()
    await scheduler.run_batch(
        workspace_id=ws_id,
        task_keys=["t1", "t2"],
        concurrency_limit=1,
        worker_fn=_sleep_task,
    )
    serial_elapsed = time.perf_counter() - t1
    assert serial_elapsed >= 0.20
