"""Deterministic and validated WorkflowPlanner selecting agents and building DAGs."""

from dataclasses import dataclass
from typing import Any

from app.agents.registry import AgentRegistry
from app.core.orchestration_types import (
    AgentType,
    DependencyType,
    PlanSelectionStatus,
    ResearchCategory,
)
from app.orchestration.dag import DAGValidationError, WorkflowDAG
from app.schemas.orchestration import (
    AgentSelectionDecision,
    ExecutionBudget,
    PlannedDependencyEdge,
    PlannedTaskNode,
    ProposedWorkflowPlan,
    ResearchRunCreateRequest,
)


@dataclass(frozen=True, slots=True)
class PlannedWorkflowResult:
    """Validated plan ready to be persisted and turned into DAG tasks."""

    research_category: ResearchCategory
    planner_mode: str
    tasks: list[PlannedTaskNode]
    dependencies: list[PlannedDependencyEdge]
    selected_agents: list[str]
    skipped_agents: list[str]
    selection_rationale: dict[str, Any]
    dag: WorkflowDAG


class WorkflowPlanner:
    """Selects specialized agents, enforces constraints, and constructs a verified DAG."""

    def __init__(self, registry: AgentRegistry) -> None:
        self.registry = registry

    def classify_query(self, payload: ResearchRunCreateRequest) -> ResearchCategory:
        """Deterministically map request context and keywords to a ResearchCategory."""
        if payload.research_category is not None:
            return payload.research_category

        q = payload.query.lower()
        if payload.target_portfolio_id is not None or any(
            kw in q
            for kw in ("portfolio", "allocation", "holdings", "rebalance", "diversification")
        ):
            if any(kw in q for kw in ("comprehensive", "investment committee", "full memo")):
                return ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH
            return ResearchCategory.PORTFOLIO_ANALYSIS
        if any(
            kw in q
            for kw in ("comprehensive", "investment committee", "should we invest", "full research")
        ):
            return ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH
        if any(kw in q for kw in ("macro", "inflation", "interest rate", "gdp", "cpi", "fed")):
            return ResearchCategory.MACROECONOMIC_RESEARCH
        if any(kw in q for kw in ("risk", "volatility", "var", "drawdown", "leverage", "credit")):
            return ResearchCategory.RISK_ANALYSIS
        if any(
            kw in q
            for kw in (
                "financial statement",
                "balance sheet",
                "income statement",
                "cash flow",
                "ebitda",
                "margin",
            )
        ):
            return ResearchCategory.FINANCIAL_PERFORMANCE
        return ResearchCategory.COMPANY_RESEARCH

    def build_plan(
        self,
        payload: ResearchRunCreateRequest,
        *,
        budget: ExecutionBudget,
    ) -> PlannedWorkflowResult:
        """Produce a validated execution plan from deterministic rules or validated proposal."""
        category = self.classify_query(payload)
        if payload.proposed_plan is not None:
            return self._validate_proposed_plan(
                category=category,
                proposed=payload.proposed_plan,
                budget=budget,
            )
        return self._build_deterministic_plan(
            category=category,
            payload=payload,
            budget=budget,
        )

    def _validate_proposed_plan(
        self,
        *,
        category: ResearchCategory,
        proposed: ProposedWorkflowPlan,
        budget: ExecutionBudget,
    ) -> PlannedWorkflowResult:
        if len(proposed.tasks) > budget.max_steps:
            raise DAGValidationError(
                f"Proposed plan requires {len(proposed.tasks)} steps, "
                f"exceeding max_steps={budget.max_steps}"
            )

        normalized_tasks: list[PlannedTaskNode] = []
        selected: list[str] = []
        decisions: list[AgentSelectionDecision] = []
        for item in proposed.tasks:
            try:
                agent = self.registry.get(item.agent_type, item.agent_version)
            except KeyError as exc:
                raise DAGValidationError(
                    "Proposed plan references unregistered/inactive agent "
                    f"{item.agent_type}:{item.agent_version}"
                ) from exc
            node = PlannedTaskNode(
                task_key=item.task_key,
                agent_type=agent.spec.agent_type,
                agent_version=agent.spec.version,
                is_optional=item.is_optional,
                priority=item.priority,
                max_retries=min(item.max_retries, agent.spec.max_retries),
                timeout_seconds=min(item.timeout_seconds, agent.spec.default_timeout_seconds),
                task_config=item.task_config,
            )
            normalized_tasks.append(node)
            selected.append(str(agent.spec.agent_type))
            decisions.append(
                AgentSelectionDecision(
                    agent_type=agent.spec.agent_type,
                    status=PlanSelectionStatus.SELECTED,
                    reason=(
                        f"Selected via caller-proposed plan validation for task {item.task_key!r}."
                    ),
                )
            )

        selected_set = {t.agent_type for t in normalized_tasks}
        skipped: list[str] = []
        for spec in self.registry.list_specs():
            if spec.agent_type not in selected_set and spec.agent_type != AgentType.TEST_STUB:
                skipped.append(str(spec.agent_type))
                decisions.append(
                    AgentSelectionDecision(
                        agent_type=spec.agent_type,
                        status=PlanSelectionStatus.SKIPPED,
                        reason="Omitted from validated proposed workflow plan.",
                    )
                )

        dag = WorkflowDAG(normalized_tasks, proposed.dependencies)
        return PlannedWorkflowResult(
            research_category=category,
            planner_mode="model_proposed_validated",
            tasks=normalized_tasks,
            dependencies=list(proposed.dependencies),
            selected_agents=selected,
            skipped_agents=skipped,
            selection_rationale={
                "category": str(category),
                "decisions": [d.model_dump() for d in decisions],
                "topological_order": dag.topological_order,
                "execution_batches": dag.execution_batches,
            },
            dag=dag,
        )

    def _task_node(
        self,
        agent_type: AgentType,
        *,
        task_key: str,
        is_optional: bool = False,
        priority: int = 100,
        parameters: dict[str, Any] | None = None,
    ) -> PlannedTaskNode:
        agent = self.registry.get(agent_type)
        return PlannedTaskNode(
            task_key=task_key,
            agent_type=agent.spec.agent_type,
            agent_version=agent.spec.version,
            is_optional=is_optional,
            priority=priority,
            max_retries=agent.spec.max_retries,
            timeout_seconds=agent.spec.default_timeout_seconds,
            task_config=dict(parameters or {}),
        )

    def _build_deterministic_plan(
        self,
        *,
        category: ResearchCategory,
        payload: ResearchRunCreateRequest,
        budget: ExecutionBudget,
    ) -> PlannedWorkflowResult:
        tasks: list[PlannedTaskNode] = []
        edges: list[PlannedDependencyEdge] = []
        decisions: list[AgentSelectionDecision] = []
        task_directives = dict(payload.parameters.get("task_directives") or {})

        def add_selected(
            agent_type: AgentType,
            *,
            reason: str,
            is_optional: bool = False,
            priority: int = 100,
        ) -> None:
            key = str(agent_type)
            tasks.append(
                self._task_node(
                    agent_type,
                    task_key=key,
                    is_optional=is_optional,
                    priority=priority,
                    parameters=dict(task_directives.get(key) or {}),
                )
            )
            decisions.append(
                AgentSelectionDecision(
                    agent_type=agent_type,
                    status=PlanSelectionStatus.SELECTED,
                    reason=reason,
                )
            )

        def add_skipped(agent_type: AgentType, reason: str) -> None:
            decisions.append(
                AgentSelectionDecision(
                    agent_type=agent_type,
                    status=PlanSelectionStatus.SKIPPED,
                    reason=reason,
                )
            )

        if category == ResearchCategory.COMPANY_RESEARCH:
            add_selected(
                AgentType.MARKET_RESEARCH, reason="Primary company and market context.", priority=10
            )
            add_selected(
                AgentType.FINANCIAL_STATEMENT,
                reason="Supporting financial statement backdrop.",
                is_optional=True,
                priority=20,
            )
            add_selected(
                AgentType.ECONOMIC_RESEARCH,
                reason="Optional macro regime backdrop.",
                is_optional=True,
                priority=30,
            )
            add_skipped(
                AgentType.RISK_ANALYSIS,
                "Dedicated risk stage not requested for basic company overview.",
            )
            add_skipped(AgentType.PORTFOLIO_ANALYSIS, "No portfolio allocation scope requested.")
            add_skipped(
                AgentType.INVESTMENT_COMMITTEE,
                "Committee synthesis runs only on comprehensive workflows.",
            )

        elif category == ResearchCategory.FINANCIAL_PERFORMANCE:
            add_selected(
                AgentType.FINANCIAL_STATEMENT, reason="Core statement and ratio focus.", priority=10
            )
            add_selected(
                AgentType.MARKET_RESEARCH,
                reason="Optional market valuation peer context.",
                is_optional=True,
                priority=20,
            )
            add_skipped(AgentType.RISK_ANALYSIS, "Focused on historical financial performance.")
            add_skipped(AgentType.PORTFOLIO_ANALYSIS, "No portfolio target provided.")
            add_skipped(
                AgentType.ECONOMIC_RESEARCH,
                "Macro stage omitted for direct financial statement check.",
            )
            add_skipped(
                AgentType.INVESTMENT_COMMITTEE,
                "Committee synthesis runs only on comprehensive workflows.",
            )

        elif category == ResearchCategory.RISK_ANALYSIS:
            add_selected(
                AgentType.MARKET_RESEARCH, reason="Volatility and market risk inputs.", priority=10
            )
            add_selected(
                AgentType.FINANCIAL_STATEMENT, reason="Leverage and liquidity inputs.", priority=10
            )
            add_selected(
                AgentType.RISK_ANALYSIS, reason="Primary risk factor aggregation.", priority=50
            )
            edges.extend(
                [
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.MARKET_RESEARCH),
                        downstream_task_key=str(AgentType.RISK_ANALYSIS),
                        dependency_type=DependencyType.REQUIRED,
                    ),
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.FINANCIAL_STATEMENT),
                        downstream_task_key=str(AgentType.RISK_ANALYSIS),
                        dependency_type=DependencyType.REQUIRED,
                    ),
                ]
            )
            add_skipped(
                AgentType.PORTFOLIO_ANALYSIS, "Single-entity risk scope without portfolio target."
            )
            add_skipped(
                AgentType.ECONOMIC_RESEARCH, "Macro overlay omitted for targeted risk check."
            )
            add_skipped(
                AgentType.INVESTMENT_COMMITTEE,
                "Committee synthesis runs only on comprehensive workflows.",
            )

        elif category == ResearchCategory.PORTFOLIO_ANALYSIS:
            has_portfolio_input = payload.target_portfolio_id is not None or bool(
                payload.parameters.get("portfolio_holdings")
            )
            add_selected(
                AgentType.MARKET_RESEARCH,
                reason="Market pricing context for portfolio scope.",
                is_optional=not has_portfolio_input,
                priority=10,
            )
            if has_portfolio_input:
                add_selected(
                    AgentType.PORTFOLIO_ANALYSIS,
                    reason="Holdings and exposure analysis for supplied portfolio.",
                    priority=10,
                )
                add_selected(
                    AgentType.RISK_ANALYSIS,
                    reason="Portfolio risk and concentration check.",
                    priority=50,
                )
                edges.extend(
                    [
                        PlannedDependencyEdge(
                            upstream_task_key=str(AgentType.PORTFOLIO_ANALYSIS),
                            downstream_task_key=str(AgentType.RISK_ANALYSIS),
                            dependency_type=DependencyType.REQUIRED,
                        ),
                        PlannedDependencyEdge(
                            upstream_task_key=str(AgentType.MARKET_RESEARCH),
                            downstream_task_key=str(AgentType.RISK_ANALYSIS),
                            dependency_type=DependencyType.OPTIONAL,
                        ),
                    ]
                )
            else:
                add_skipped(
                    AgentType.PORTFOLIO_ANALYSIS,
                    "Portfolio data unavailable; skipped rather than fabricating holdings.",
                )
                add_skipped(
                    AgentType.RISK_ANALYSIS,
                    "Portfolio risk skipped because no portfolio target or holdings were supplied.",
                )
            add_skipped(
                AgentType.FINANCIAL_STATEMENT,
                "Portfolio-level run skips single-company filing stage.",
            )
            add_skipped(
                AgentType.ECONOMIC_RESEARCH,
                "Macro overlay omitted for portfolio composition check.",
            )
            add_skipped(
                AgentType.INVESTMENT_COMMITTEE,
                "Committee synthesis runs only on comprehensive workflows.",
            )

        elif category == ResearchCategory.MACROECONOMIC_RESEARCH:
            add_selected(
                AgentType.ECONOMIC_RESEARCH,
                reason="Primary macro indicators and cycle study.",
                priority=10,
            )
            add_selected(
                AgentType.MARKET_RESEARCH,
                reason="Optional equity/market sensitivity check.",
                is_optional=True,
                priority=20,
            )
            add_skipped(
                AgentType.FINANCIAL_STATEMENT, "Macro research does not require company statements."
            )
            add_skipped(
                AgentType.RISK_ANALYSIS, "Dedicated company/portfolio risk stage not required."
            )
            add_skipped(AgentType.PORTFOLIO_ANALYSIS, "No portfolio target provided.")
            add_skipped(
                AgentType.INVESTMENT_COMMITTEE,
                "Committee synthesis runs only on comprehensive workflows.",
            )

        else:  # COMPREHENSIVE_INVESTMENT_RESEARCH
            add_selected(
                AgentType.MARKET_RESEARCH, reason="Market & sector research wave.", priority=10
            )
            add_selected(
                AgentType.FINANCIAL_STATEMENT,
                reason="Fundamental statement analysis wave.",
                priority=10,
            )
            add_selected(
                AgentType.ECONOMIC_RESEARCH,
                reason="Macroeconomic backdrop wave.",
                is_optional=True,
                priority=10,
            )
            if payload.target_portfolio_id is not None:
                add_selected(
                    AgentType.PORTFOLIO_ANALYSIS,
                    reason="Target portfolio included in comprehensive investment check.",
                    is_optional=True,
                    priority=10,
                )
            else:
                add_skipped(
                    AgentType.PORTFOLIO_ANALYSIS, "No target_portfolio_id specified for this run."
                )

            add_selected(
                AgentType.RISK_ANALYSIS, reason="Synthesize company and macro risks.", priority=50
            )
            edges.extend(
                [
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.MARKET_RESEARCH),
                        downstream_task_key=str(AgentType.RISK_ANALYSIS),
                        dependency_type=DependencyType.REQUIRED,
                    ),
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.FINANCIAL_STATEMENT),
                        downstream_task_key=str(AgentType.RISK_ANALYSIS),
                        dependency_type=DependencyType.REQUIRED,
                    ),
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.ECONOMIC_RESEARCH),
                        downstream_task_key=str(AgentType.RISK_ANALYSIS),
                        dependency_type=DependencyType.OPTIONAL,
                    ),
                ]
            )

            add_selected(
                AgentType.INVESTMENT_COMMITTEE,
                reason="Final cross-agent synthesis without direct external MCP access.",
                priority=90,
            )
            edges.extend(
                [
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.RISK_ANALYSIS),
                        downstream_task_key=str(AgentType.INVESTMENT_COMMITTEE),
                        dependency_type=DependencyType.REQUIRED,
                    ),
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.MARKET_RESEARCH),
                        downstream_task_key=str(AgentType.INVESTMENT_COMMITTEE),
                        dependency_type=DependencyType.REQUIRED,
                    ),
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.FINANCIAL_STATEMENT),
                        downstream_task_key=str(AgentType.INVESTMENT_COMMITTEE),
                        dependency_type=DependencyType.REQUIRED,
                    ),
                ]
            )
            if payload.target_portfolio_id is not None:
                edges.append(
                    PlannedDependencyEdge(
                        upstream_task_key=str(AgentType.PORTFOLIO_ANALYSIS),
                        downstream_task_key=str(AgentType.INVESTMENT_COMMITTEE),
                        dependency_type=DependencyType.OPTIONAL,
                    )
                )

        if len(tasks) > budget.max_steps:
            raise DAGValidationError(
                f"Planned workflow requires {len(tasks)} tasks, "
                f"exceeding max_steps={budget.max_steps}"
            )

        dag = WorkflowDAG(tasks, edges)
        selected_agents = [
            d.agent_type for d in decisions if d.status == PlanSelectionStatus.SELECTED
        ]
        skipped_agents = [
            d.agent_type for d in decisions if d.status == PlanSelectionStatus.SKIPPED
        ]
        return PlannedWorkflowResult(
            research_category=category,
            planner_mode="deterministic",
            tasks=tasks,
            dependencies=edges,
            selected_agents=[str(a) for a in selected_agents],
            skipped_agents=[str(a) for a in skipped_agents],
            selection_rationale={
                "category": str(category),
                "decisions": [d.model_dump() for d in decisions],
                "topological_order": dag.topological_order,
                "execution_batches": dag.execution_batches,
            },
            dag=dag,
        )
