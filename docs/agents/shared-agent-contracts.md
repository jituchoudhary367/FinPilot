# Shared Agent Contracts & Execution Lifecycle

All six specialized financial research agents subclass `SpecializedResearchAgent(BaseResearchAgent)` in `app/agents/shared/base_specialist.py` and run inside the Phase 6 `AgentRuntime` and `ExecutionManager`.

## Execution Lifecycle

1. `BaseResearchAgent.validate_input(AgentInput)`: verifies agent identity, `ResearchContext.workspace_id` isolation, and Investment Committee external-tool prohibition.
2. `SpecializedResearchAgent`: handles authorized MCP Gateway calls via `AgentMCPBridge`, scans user queries and external tool responses for prompt injection, and loads workspace-scoped Phase 3/5 DB entities.
3. Domain analyzer executes pure deterministic Decimal/quantitative analytics.
4. Optional `LLMProvider.generate_structured(...)` adds narrative interpretation when enabled without performing authoritative calculations.
5. `AgentRuntime` + `OutputCollector` validate Pydantic output schemas, workspace provenance ownership (`evidence_id`, `calculation_id`), and persist `AgentExecution`, `AgentOutputRecord`, `ExecutionCheckpoint`, and `WorkflowEvent` records.
