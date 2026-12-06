# Research Creation Flow

The FinPilot Research Creation Wizard (`/research/new`) converts analyst inputs into validated, reproducible multi-agent workflow submissions (`POST /api/v1/research`).

## 4-Step Creation Wizard

1. **Step 1 — Research Objective & Type**:
   - Captures an optional descriptive `title`, mandatory `query` objective (minimum 3 characters), and one of six supported `research_category` values (`company_research`, `financial_performance`, `risk_analysis`, `portfolio_analysis`, `macroeconomic_research`, `comprehensive_investment_research`).
2. **Step 2 — Supported Scope & Workspace Entities**:
   - Binds the run to registered workspace entities (`target_company_id`, `target_portfolio_id`), comma-separated `tickers`, `reporting_period`, `currency`, `geography`, `time_horizon`, optional focus instructions, and validated `evidence_ids`.
   - When `portfolio_analysis` is selected, a workspace portfolio is required before advancing.
3. **Step 3 — Agents & Orchestration Plan Preview**:
   - Queries `/api/v1/agents` to preview expected domain agents (`Market Research`, `Financial Statement`, `Economic Research`, `Risk Analysis`, `Portfolio Analysis`, `Investment Committee`).
   - Explicitly displays auto-skip rules (for example, omitting a target portfolio automatically marks `Portfolio Analysis Agent` as skipped rather than fabricating holdings data).
4. **Step 4 — Review & Submit**:
   - Summarizes selected parameters and enforces a single-flight submit guard (`submitting` state) before redirecting to `/research/[runId]`.
