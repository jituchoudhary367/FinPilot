# Workflow Planning & Agent Routing

## Query Classification & Routing Categories

`WorkflowPlanner` maps research requests to one of six `ResearchCategory` modes:

| Research Category | Primary Selected Agents | Optional / Parallel | Synthesis / Sequential Dependency |
| :--- | :--- | :--- | :--- |
| `company_research` | `market_research` | `financial_statement`, `economic_research` | Independent wave |
| `financial_performance` | `financial_statement` | `market_research` | Independent wave |
| `risk_analysis` | `market_research`, `financial_statement`, `risk_analysis` | — | `risk_analysis` requires `market_research` + `financial_statement` |
| `portfolio_analysis` | `portfolio_analysis`, `risk_analysis` | `market_research` | `risk_analysis` requires `portfolio_analysis`, optional `market_research` |
| `macroeconomic_research` | `economic_research` | `market_research` | Independent wave |
| `comprehensive_investment_research` | `market_research`, `financial_statement`, `risk_analysis`, `investment_committee` | `economic_research`, `portfolio_analysis` (when `target_portfolio_id` is present) | Parallel specialists -> `risk_analysis` -> `investment_committee` |

## Transparency & Proposed Plan Guardrails

- Every `WorkflowPlan` records `selected_agents`, `skipped_agents`, and a per-agent `selection_rationale` list explaining why each specialized agent was selected or omitted.
- When `proposed_plan` is supplied, `WorkflowPlanner` deterministically rejects:
  - Unregistered or inactive `(agent_type, agent_version)` combinations.
  - Plans exceeding `ExecutionBudget.max_steps`.
  - Cycles, self-loops, duplicate `task_key` entries, or dangling dependency edges via `WorkflowDAG`.
