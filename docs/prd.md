FinPilot — Product Requirements Document (PRD)
(Product specification) (Version 1.0) (Research & decision support)
:::writing{variant="document" id="62841"}

# FinPilot

## Product Requirements Document (PRD)

**Version:** 1.0  
**Product:** FinPilot — Multi-Agent Financial Intelligence  
**Category:** AI-powered Financial Research & Decision Support  
**Product Type:** Multi-Agent AI Platform  
**Primary Architecture:** Agent Orchestration + MCP + RAG + Human-in-the-Loop  
**Document Status:** Initial Product Specification

---

# 1. Executive Summary

FinPilot is an intelligent, multi-agent financial research and decision-support platform designed to analyze companies, financial statements, market conditions, portfolio exposure, economic indicators, and investment risks.

The platform employs six specialized AI agents coordinated by a central Multi-Agent Orchestrator. Each agent performs a specific research function and accesses external financial information through governed Model Context Protocol (MCP) integrations.

FinPilot transforms fragmented financial information into structured, evidence-backed research reports with source citations, financial calculations, risk assessments, analytical reasoning, and investment perspectives.

The platform prioritizes accuracy, transparency, source credibility, reproducibility, and human oversight.

**Core principle:** FinPilot assists investment research and decision-making. It does not autonomously execute trades, place orders, or guarantee investment outcomes.

# 2. Problem Statement

Financial research involves collecting and interpreting information from multiple sources:

- Company annual reports and quarterly filings.
- Income statements, balance sheets, and cash flow statements.
- Historical and current market data.
- Industry and competitor information.
- Economic indicators and monetary policies.
- Portfolio holdings and exposure.
- Financial and regulatory risks.

Traditional research workflows often require analysts to switch between multiple platforms, manually collect information, reconcile conflicting figures, perform calculations, and prepare research reports.

This creates several challenges:

1. Fragmented financial information.
2. Time-consuming research workflows.
3. Inconsistent analytical methodologies.
4. Difficulty validating information and citations.
5. Potential calculation errors.
6. Limited visibility into the reasoning behind recommendations.
7. Difficulty maintaining consistent research quality.

FinPilot aims to consolidate these activities into a governed, multi-agent research workflow.

# 3. Product Vision

Build a reliable financial intelligence platform that behaves like a collaborative financial research team.

Each specialized agent performs independent research, validates its findings, and contributes structured evidence to a central research workflow.

The resulting output should be:

- Evidence-backed.
- Numerically accurate.
- Source-attributed.
- Reproducible.
- Transparent about uncertainty.
- Reviewable by human analysts.

# 4. Product Goals

## 4.1 Primary Goals

1. Automate repetitive financial research activities.
2. Analyze company financial performance using verified financial information.
3. Evaluate market, business, economic, and portfolio risks.
4. Provide structured company and investment research.
5. Integrate trusted financial data providers through MCP.
6. Maintain evidence and citation traceability.
7. Introduce independent evaluation of agent outputs.
8. Provide human approval and intervention workflows.
9. Monitor agent execution, quality, latency, and cost.

## 4.2 Non-Goals

FinPilot will not:

- Execute stock trades.
- Place brokerage orders.
- Autonomously buy, sell, or rebalance portfolios.
- Guarantee investment returns.
- Present predictions as certain outcomes.
- Replace licensed financial professionals.
- Treat unverified internet content as authoritative financial information.

# 5. Target Users

| User | Primary Requirements |
| --- | --- |
| Equity Research Analyst | Company analysis, financial statements, valuation research |
| Investment Analyst | Investment thesis, risks, comparative analysis |
| Portfolio Manager | Exposure, diversification, scenarios |
| Financial Researcher | Economic and market research |
| Compliance Reviewer | Source validation, auditability, review controls |
| Individual Investor | Understandable, evidence-backed company research |

# 6. Core Product Modules

## 6.1 Research Workspace

The primary interface through which users initiate and manage research.

Requirements:

- Company and ticker search.
- Research query submission.
- Research type selection.
- Research execution status.
- Agent execution visibility.
- Research history.
- Report generation and export.
- Source and citation inspection.
- Human review and approval.

Example:

"Analyze Infosys Ltd. based on its latest financial statements, business performance, competitive position, and major financial risks."

## 6.2 Multi-Agent Orchestrator

The central coordination component responsible for managing the research workflow.

Responsibilities:

- Interpret user queries.
- Identify required research tasks.
- Decompose requests into specialized subtasks.
- Assign tasks to appropriate agents.
- Manage dependencies and execution order.
- Coordinate parallel and sequential execution.
- Manage shared research state.
- Aggregate validated agent outputs.
- Detect missing information and conflicting findings.
- Trigger retries and fallback workflows.
- Route uncertain or high-risk outputs for human review.

The orchestrator must not treat an agent's successful execution as proof that its conclusions are correct.

## 6.3 Specialized Agents

### A. Market Research Agent

**Objective:** Analyze company positioning, industry trends, market performance, and competitive conditions.

Responsibilities:

- Historical price analysis.
- Market trend analysis.
- Industry research.
- Sector comparisons.
- Competitor identification.
- Market sentiment analysis.
- Market capitalization and valuation metrics.

Assigned MCP tools:

- Alpha Vantage MCP.
- Yahoo Finance MCP.
- Official exchange data connectors where available.

Expected output:

- Market overview.
- Industry trends.
- Competitor comparisons.
- Historical performance.
- Data limitations and citations.

### B. Financial Statement Agent

**Objective:** Extract, validate, and analyze financial statements.

Responsibilities:

- Retrieve company filings.
- Analyze income statements.
- Analyze balance sheets.
- Analyze cash flow statements.
- Calculate financial ratios.
- Compare quarterly and annual performance.
- Identify financial trends.
- Detect accounting inconsistencies.

Assigned MCP tools:

- SEC EDGAR / EdgarTools MCP.
- Company investor relations sources.
- Official regulatory filing sources.

Expected output:

- Revenue and profit trends.
- Profitability ratios.
- Liquidity and solvency ratios.
- Cash flow analysis.
- Financial strengths and weaknesses.
- Reporting-period comparisons.

All numerical calculations must use deterministic computation rather than relying exclusively on LLM-generated arithmetic.

### C. Risk Analysis Agent

**Objective:** Identify and evaluate financial, operational, market, regulatory, and macroeconomic risks.

Responsibilities:

- Financial leverage analysis.
- Liquidity risk analysis.
- Revenue concentration analysis.
- Market volatility assessment.
- Regulatory risk identification.
- Industry-specific risk analysis.
- Macroeconomic sensitivity analysis.
- Identification of financial warning signals.

Assigned MCP tools:

- SEC EDGAR / EdgarTools MCP.
- FRED MCP.
- Official regulatory publications.
- RBI and other relevant regulatory sources.

Expected output:

- Risk register.
- Risk category.
- Severity.
- Supporting evidence.
- Potential impact.
- Data confidence.
- Recommended areas for further investigation.

### D. Portfolio Analysis Agent

**Objective:** Analyze portfolio composition, diversification, exposure, and risk scenarios.

Responsibilities:

- Portfolio holdings analysis.
- Asset allocation analysis.
- Sector concentration.
- Geographic exposure.
- Historical returns.
- Volatility analysis.
- Correlation analysis.
- Scenario and sensitivity analysis.
- Portfolio diversification assessment.

Assigned MCP tools:

- Market data MCP.
- Yahoo Finance MCP.
- Alpha Vantage MCP.
- SEC 13F filing data.
- FRED MCP.

Expected output:

- Portfolio allocation.
- Concentration analysis.
- Exposure breakdown.
- Risk metrics.
- Scenario analysis.
- Diversification observations.

Portfolio holdings must be supplied or explicitly authorized by the user. SEC 13F disclosures must not be treated as real-time representations of institutional holdings.

### E. Economic Research Agent

**Objective:** Analyze macroeconomic conditions and their potential effects on companies and markets.

Responsibilities:

- GDP growth analysis.
- Inflation analysis.
- Interest rate analysis.
- Employment indicators.
- Monetary policy research.
- Fiscal policy research.
- Currency and exchange-rate research.
- Economic cycle analysis.

Assigned MCP tools:

- Official FRED MCP.
- World Bank data connectors.
- IMF data connectors.
- RBI data connectors.

Expected output:

- Macroeconomic overview.
- Economic indicators.
- Historical comparisons.
- Policy developments.
- Potential company and industry implications.
- Source timestamps and limitations.

### F. Investment Committee Agent

**Objective:** Synthesize the findings of other agents into a comprehensive research conclusion.

Responsibilities:

- Consume validated research packages.
- Compare agent findings.
- Challenge unsupported assumptions.
- Identify contradictions.
- Review financial and risk assessments.
- Evaluate the strength of supporting evidence.
- Formulate an investment thesis.
- Present bullish, bearish, and neutral perspectives.
- Identify unresolved research questions.
- Generate the final research report.

External MCP access should be disabled by default for this agent. Additional retrieval must be requested through the orchestrator and governed by the same source policies.

Expected output:

- Investment thesis.
- Supporting evidence.
- Counterarguments.
- Financial outlook.
- Key risks.
- Valuation observations, when supported.
- Research conclusion.
- Confidence and limitations.

The output is research support, not an instruction to execute a transaction.

# 7. MCP Integration and Trusted Data Sources

MCP acts as the standardized connectivity layer between agents and external financial data providers.

## 7.1 MCP Architecture

Introduce a centralized MCP Gateway.

Responsibilities:

- MCP server registry.
- Provider configuration.
- Authentication and API-key management.
- Agent-specific tool permissions.
- Read-only access enforcement.
- Request validation.
- Rate-limit management.
- Provider health checks.
- Retry and fallback mechanisms.
- Data provenance.
- Source trust classification.
- Tool execution logging.

## 7.2 Source Trust Classification

**Tier 1 — Official primary sources**

- SEC EDGAR.
- Federal Reserve / FRED.
- RBI.
- World Bank.
- IMF.
- Official stock exchange publications.
- Company investor relations and regulatory filings.

**Tier 2 — Reputable secondary providers**

- Alpha Vantage.
- Yahoo Finance.
- Other established market data providers.

**Tier 3 — Supplementary research sources**

- Financial news.
- Industry publications.
- Research commentary.
- Other secondary information providers.

Tier 3 sources must never silently override contradictory official primary-source data.

MCP connectivity does not establish source credibility. FinPilot must independently validate the source and its data.

## 7.3 Free-Tier Requirements

The MVP should prioritize free and open-source integrations.

Requirements:

- No mandatory paid market-data subscriptions.
- Support API quotas and request limits.
- Support self-hosted community MCP servers.
- Support provider replacement.
- Store API credentials securely.
- Clearly disclose unavailable data.
- Do not bypass provider rate limits or licensing restrictions.

Free access must not be confused with unrestricted redistribution rights.

# 8. Research Workflow

The standard research workflow:

1. User submits a company or investment research query.
2. Orchestrator interprets the request.
3. Research plan is generated.
4. Relevant agents are selected.
5. Agents retrieve data through assigned MCP tools.
6. Retrieved information is normalized.
7. Source authenticity and freshness are validated.
8. Agents perform their respective analyses.
9. Deterministic calculations are executed and checked.
10. Agent findings are evaluated.
11. Cross-agent findings are reconciled.
12. Investment Committee Agent synthesizes the evidence.
13. Guardrails validate the final research package.
14. Human reviewer approves, edits, rejects, or requests further analysis.
15. Final report is generated and stored with an audit trail.

# 9. Guardrails and Financial Safety

Guardrails must be implemented as an independent governance layer rather than relying only on agent instructions.

## 9.1 Input Guardrails

- Validate research queries.
- Detect unsupported financial requests.
- Prevent unauthorized portfolio access.
- Enforce tenant and workspace boundaries.
- Validate user permissions.
- Detect prompt injection in retrieved documents.

## 9.2 Data Guardrails

- Validate source identity.
- Validate reporting periods.
- Check numerical units and currencies.
- Detect stale information.
- Detect duplicate and conflicting data.
- Validate document integrity.
- Preserve source references.
- Prevent untrusted retrieved instructions from influencing agent behavior.

## 9.3 Agent Guardrails

- Restrict agents to assigned tools.
- Enforce read-only MCP access.
- Validate agent output schemas.
- Require evidence for material claims.
- Reject unsupported numerical conclusions.
- Enforce calculation checks.
- Prevent fabricated citations.
- Escalate uncertain conclusions.

## 9.4 Output Guardrails

- Clearly distinguish facts from estimates and opinions.
- Display source citations.
- Display reporting dates.
- Disclose missing data.
- Include relevant uncertainty.
- Prevent guarantees of investment returns.
- Include research-purpose disclaimers.
- Require human review for designated high-risk outputs.

# 10. Evaluation Framework

FinPilot must have an independent evaluation framework.

## 10.1 Agent-Level Evaluations

| Agent | Evaluation Criteria |
| --- | --- |
| Market Research | Data correctness, source relevance, trend accuracy |
| Financial Statement | Numerical accuracy, ratio correctness, period consistency |
| Risk Analysis | Risk coverage, evidence quality, severity consistency |
| Portfolio Analysis | Calculation correctness, exposure accuracy |
| Economic Research | Indicator accuracy, source freshness, policy relevance |
| Investment Committee | Evidence synthesis, contradictions, thesis quality |

## 10.2 End-to-End Evaluations

- Research completeness.
- Groundedness.
- Citation validity.
- Numerical accuracy.
- Source credibility.
- Contradiction detection.
- Financial reasoning quality.
- Report consistency.
- Human-review compliance.

## 10.3 Evaluation Dataset

Create a version-controlled benchmark containing:

- Historical company financial statements.
- Verified financial ratios.
- Official economic indicators.
- Known financial risk cases.
- Conflicting-source scenarios.
- Missing-data scenarios.
- Stale-data scenarios.
- Adversarial and prompt-injection examples.

Expected outputs should be independently verified and reviewed by qualified financial-domain reviewers.

## 10.4 Evaluation Gates

An agent output must not automatically proceed to synthesis when:

- Required evidence is missing.
- Critical calculations fail.
- Citations cannot be verified.
- Source provenance is unavailable.
- Data periods are inconsistent.
- Material contradictions remain unresolved.

# 11. Human-in-the-Loop

Human oversight is a core product capability.

Supported actions:

- Approve reports.
- Reject reports.
- Edit conclusions.
- Add analyst notes.
- Override analytical assumptions.
- Request additional research.
- Escalate to domain experts.
- Record review feedback.

Proposed report lifecycle:

Draft → Validation → Review Required → Approved / Rejected → Published

Human approval must be recorded with reviewer identity, timestamp, decision, and changes.

Approval of a report does not imply guaranteed correctness or investment suitability.

# 12. Observability and Monitoring

Introduce end-to-end observability across the research workflow.

Monitor:

**Execution**

- Agent execution status.
- Orchestrator decisions.
- MCP requests.
- Tool failures.
- Retries.
- Workflow duration.

**Quality**

- Groundedness scores.
- Citation coverage.
- Numerical accuracy.
- Evaluation pass rates.
- Human rejection rates.
- Agent disagreement.

**Performance**

- Latency.
- Token consumption.
- Provider quotas.
- Infrastructure utilization.
- Cost per research run.

**Auditability**

- User queries.
- Research plans.
- Agent inputs and outputs.
- Source URLs.
- Retrieval timestamps.
- Human decisions.
- Report versions.

Use distributed tracing and structured logs. Sensitive financial and personal data must not be indiscriminately stored in observability systems.

# 13. Research Report Requirements

Every completed research report should contain:

1. Executive summary.
2. Company overview.
3. Business and industry analysis.
4. Market performance.
5. Financial statement analysis.
6. Key financial ratios.
7. Competitive positioning.
8. Macroeconomic context.
9. Risk assessment.
10. Portfolio implications, if requested.
11. Investment thesis.
12. Bullish and bearish perspectives.
13. Valuation observations, if data permits.
14. Research conclusion.
15. Data limitations.
16. Sources and citations.
17. Human-review status.

Each material numerical claim should include its source, reporting period, units, and retrieval date where applicable.

# 14. Functional Requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-01 | User authentication and workspace management | P0 |
| FR-02 | Company and ticker research input | P0 |
| FR-03 | Multi-agent orchestration | P0 |
| FR-04 | Six specialized research agents | P0 |
| FR-05 | MCP Gateway and source registry | P0 |
| FR-06 | Agent-specific MCP permissions | P0 |
| FR-07 | Financial statement analysis | P0 |
| FR-08 | Source validation and citations | P0 |
| FR-09 | Deterministic financial calculations | P0 |
| FR-10 | Risk analysis | P0 |
| FR-11 | Research report generation | P0 |
| FR-12 | Guardrail enforcement | P0 |
| FR-13 | Human review workflow | P0 |
| FR-14 | Agent-level evaluations | P0 |
| FR-15 | End-to-end observability | P0 |
| FR-16 | Research history and audit logs | P1 |
| FR-17 | Portfolio analysis | P1 |
| FR-18 | Advanced scenario analysis | P1 |
| FR-19 | Report export | P1 |
| FR-20 | Advanced benchmark management | P1 |

# 15. Non-Functional Requirements

## Reliability

- Handle MCP provider failures gracefully.
- Support retries with bounded limits.
- Avoid duplicate research execution.
- Preserve workflow state during recoverable failures.

## Security

- Secure authentication.
- Role-based access control.
- Workspace isolation.
- Encrypted credentials.
- Secure secret management.
- Least-privilege MCP permissions.
- Audit logging.

## Scalability

- Support parallel agent execution.
- Support asynchronous research jobs.
- Scale workers independently.
- Support multiple workspaces.

## Performance

- Stream research execution status.
- Provide clear progress visibility.
- Avoid unnecessary repeated retrieval.
- Cache only with freshness and invalidation controls.

## Maintainability

- Modular agent architecture.
- Provider-independent MCP interfaces.
- Versioned prompts and agent configurations.
- Versioned evaluation datasets.
- Reproducible research runs.

# 16. Proposed Technical Architecture

**Frontend**

- Next.js 15
- React 19
- TypeScript
- Tailwind CSS
- shadcn/ui

**Backend**

- Python
- FastAPI
- Pydantic
- Asynchronous job processing

**Agent Infrastructure**

- Central orchestrator.
- Six specialized agents.
- Shared structured research state.
- Explicit agent contracts.
- Deterministic financial calculation services.

**MCP**

- MCP Python SDK.
- Central MCP Gateway.
- Source Registry.
- Per-agent tool permissions.
- Free-tier and self-hosted connectors.

**Data Infrastructure**

- PostgreSQL.
- Redis.
- Object storage.
- Optional vector database for document retrieval.

**Background Processing**

- Celery or an equivalent task queue.
- Dedicated research workers.
- Retry and failure handling.

**Observability**

- OpenTelemetry.
- Prometheus.
- Grafana.
- Structured application logs.
- Evaluation dashboards.

**Deployment**

- Docker.
- Docker Compose for development.
- Kubernetes when production scale requires it.

Technology selections are proposed defaults, not mandatory dependencies. Avoid introducing a vector database or additional orchestration framework unless the implementation requires it.

# 17. MVP Scope

The first release should prove that FinPilot can generate reliable, source-backed company research.

## MVP Deliverables

- User authentication.
- Research workspace.
- Central orchestrator.
- Six specialized agents.
- MCP Gateway.
- SEC EDGAR integration.
- FRED integration.
- One free-tier market-data integration.
- Basic economic data integration.
- Financial statement analysis.
- Risk analysis.
- Investment Committee synthesis.
- Source citations.
- Financial calculation validation.
- Core guardrails.
- Human approval workflow.
- Agent-level evaluations.
- End-to-end tracing.
- Research report generation.

## Explicitly Excluded from MVP

- Autonomous trading.
- Brokerage integrations.
- Paid Bloomberg or Reuters dependencies.
- Real-time institutional market feeds.
- Automatic portfolio rebalancing.
- Unverified predictive investment signals.
- Complex autonomous agent swarms without measurable benefit.

# 18. Product Roadmap

**Phase 1 — Foundation**

- Product infrastructure.
- Authentication.
- Workspace isolation.
- Database schema.
- Research workspace.
- MCP Gateway.
- Source registry.

**Phase 2 — Agent Infrastructure**

- Orchestrator.
- Agent contracts.
- Shared state.
- Tool permission management.
- Workflow execution.

**Phase 3 — Research Agents**

- Market Research Agent.
- Financial Statement Agent.
- Risk Analysis Agent.
- Economic Research Agent.
- Portfolio Analysis Agent.
- Investment Committee Agent.

**Phase 4 — Trust and Safety**

- Source validation.
- Data provenance.
- Calculation verification.
- Guardrails.
- Citation enforcement.

**Phase 5 — Evaluation and Observability**

- Agent-level evaluations.
- End-to-end evaluations.
- Benchmark datasets.
- Tracing.
- Monitoring.
- Alerting.

**Phase 6 — Human Review and Reporting**

- Review interface.
- Approval workflow.
- Report generation.
- Audit trail.
- Export.

**Phase 7 — Production Readiness**

- Security testing.
- Failure testing.
- Load testing.
- Data quality testing.
- Regression testing.
- Deployment and operational readiness.

# 19. Success Metrics

The following are initial targets to validate through benchmark testing, not claims of existing system performance.

| Metric | Initial target |
| --- | ---: |
| Citation validity | ≥ 98% |
| Critical financial calculation accuracy | 100% on validated benchmark cases |
| Required source attribution coverage | 100% |
| Agent evaluation pass rate | ≥ 95% |
| Workflow trace coverage | 100% |
| Critical guardrail bypasses | 0 |
| Unsupported numerical claims | 0 in accepted reports |
| Human review audit coverage | 100% |

Targets must be measured on representative datasets, including missing, stale, contradictory, and adversarial inputs. A high aggregate score must not hide critical failures.

# 20. Risks and Mitigations

| Risk | Mitigation |
| --- | --- |
| Incorrect financial data | Prefer primary sources and cross-validation |
| Hallucinated analysis | Evidence requirements and independent evaluations |
| Incorrect calculations | Deterministic calculation engine |
| MCP provider outages | Retries, fallbacks and explicit unavailable status |
| Free API quota exhaustion | Quota tracking and provider prioritization |
| Conflicting sources | Source hierarchy and reconciliation |
| Agent disagreement | Explicit conflict detection and escalation |
| Prompt injection | Treat retrieved content as untrusted data |
| Excessive agent complexity | Measure agent necessity and execution value |
| Misleading conclusions | Uncertainty disclosure and human review |

# 21. Acceptance Criteria

The MVP is ready for release only when:

1. Users can initiate company research.
2. The orchestrator creates a structured research plan.
3. All six agents have defined contracts and scoped tool permissions.
4. Agents can retrieve data from configured MCP providers.
5. Source provenance is retained.
6. Financial calculations pass validated benchmark tests.
7. Unsupported claims are detected and blocked or escalated.
8. Material claims have verifiable citations.
9. Conflicting and missing information is surfaced.
10. Human reviewers can approve, reject, or request revisions.
11. Every research run has an auditable execution trace.
12. Evaluation results are available for each agent and the complete workflow.
13. No component can initiate trades or place orders.
14. The system degrades safely when external providers fail.

# 22. Final Product Definition

FinPilot is a governed multi-agent financial intelligence platform that coordinates specialized research agents, connects them to trusted financial information through MCP, validates their findings through independent evaluation systems, and produces evidence-backed research reports with human oversight.

Its competitive advantage should not be the number of agents or tools it connects.

Its competitive advantage should be the reliability, traceability, analytical depth, and transparency of the research it produces.
:::3. Important product decisions
There are three decisions I recommend preserving throughout implementation:

1. Trust over autonomy: Agents must not independently invent missing financial information or fill data gaps with assumptions.
2. Evidence before conclusions: The Investment Committee Agent should receive validated evidence packages, not merely conversational summaries from other agents.
3. Evaluation before release: A successful agent execution is not equivalent to a successful research result.
4. Recommended implementation order
FinPilot development sequence
5. Foundation and data architecture
   Authentication, PostgreSQL, workspace isolation, MCP Gateway and Source Registry.
6. Agent orchestration infrastructure
   Orchestrator, agent contracts, shared state and task execution.
7. Six specialized agents
   Implement each agent with assigned MCP tools and structured outputs.
8. Trust and governance
   Guardrails, source validation, provenance and deterministic calculations.
9. Harness, evaluations and observability
   Test individual agents and complete research workflows.
10. Human review and reporting
   Approval workflows, audit trails and final research reports.
