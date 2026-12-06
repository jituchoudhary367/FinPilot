# Investment Committee Agent

## Responsibilities

Acts strictly as the final synthesis layer examining validated outputs from specialist agents (`MarketResearchAgent`, `FinancialStatementAgent`, `RiskAnalysisAgent`, `EconomicResearchAgent`, and optional `PortfolioAnalysisAgent`).

## Security & Tool Isolation

- Registered with `is_restricted_external_tools=True` and empty `allowed_tool_names=()`.
- Prohibited from calling external MCP tools at agent validation, `AgentMCPBridge`, and Phase 4 MCP Gateway.

## Synthesis & Evidence Guardrails

- Excludes failed, timed-out, blocked, or cancelled upstream outputs from validated inputs and lowers completeness.
- Deduplicates shared `evidence_id` citations across agents so repeated citations are never miscounted as independent corroboration.
- Preserves cross-agent contradictions (`cross_agent_conflicts`) and bearish factors alongside bullish arguments.
- Never invents fair value, target price, expected return, or personalized buy/sell/hold advice (`overall_assessment.classification` in `POSITIVE`, `MIXED`, `NEGATIVE`, `INSUFFICIENT_INFORMATION`; `is_investment_advice=False`).

## Prompt Version

- **Prompt Version**: `2026.12.v1`.
