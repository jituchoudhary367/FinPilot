# FinPilot Agent Runtime Architecture

## Overview

The FinPilot Agent Runtime provides a standardized, workspace-scoped execution harness for all specialized financial research agents and contract-compliant test stubs without embedding premature domain business logic.

## Core Components

- **Common Contract (`app/agents/base.py`)**: Every agent subclasses `BaseResearchAgent`, declaring versioned `AgentSpec` metadata (`agent_name`, `agent_type`, `version`, `capabilities`, `allowed_tool_names`, `default_timeout_seconds`, `max_retries`, `is_restricted_external_tools`) and implementing:
  - `validate_input(AgentInput)`
  - `execute(AgentInput, *, mcp_bridge, llm_provider) -> AgentOutput`
  - `validate_output(AgentOutput)`
  - `get_execution_metadata(AgentInput, AgentOutput)`
- **Agent Registry (`app/agents/registry.py`)**: Registers versioned agents keyed by `(agent_type, version)` and synchronizes specs into `agent_registrations`. Pre-registers all six FinPilot specialized agents:
  1. `Market Research Agent` (`market_research`)
  2. `Financial Statement Agent` (`financial_statement`)
  3. `Risk Analysis Agent` (`risk_analysis`)
  4. `Portfolio Analysis Agent` (`portfolio_analysis`)
  5. `Economic Research Agent` (`economic_research`)
  6. `Investment Committee Agent` (`investment_committee` — `is_restricted_external_tools=True`, empty `allowed_tool_names`)
- **Runtime Harness (`app/agents/runtime.py`)**: Wraps agent execution inside `asyncio.wait_for(..., timeout=timeout_seconds)`, validates `AgentInput` & `AgentOutput`, scrubs sensitive keys, classifies errors into `OrchestrationFailureCategory`, and returns typed `AgentRuntimeOutcome` records.
- **MCP Bridge (`app/agents/mcp_bridge.py`)**: Connects authorized specialist agents to the Phase 4 `execute_mcp_tool` gateway, checks per-agent capability allowlists, preserves Investment Committee default-deny, and immediately restores PostgreSQL `SET LOCAL` tenant RLS context after internal MCP commits.
- **LLM Abstraction (`app/llm/base.py`, `app/llm/providers.py`)**: Provider-independent structured JSON interface (`LLMProvider`) supporting `MockStructuredLLMProvider`, `OpenAICompatibleLLMProvider`, and explicit `LLMProviderRegistry` fallback tracking.
