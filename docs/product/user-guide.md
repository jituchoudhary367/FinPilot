# FinPilot End-to-End User Guide

This guide walks analysts through conducting end-to-end institutional financial research in FinPilot.

## 1. Sign In & Select a Workspace

1. Sign in at `/login` (or create an account at `/register`) and create/select your active workspace from the header workspace switcher or `/workspaces`.
2. Confirm your workspace role (`owner`, `admin`, `member`, or read-only `viewer`) shown beside the workspace badge.

## 2. Launch a Multi-Agent Research Workflow

1. Navigate to **Research** -> **New Research Workflow** (`/research/new`).
2. Enter your research title/objective and choose a category (e.g., `Company Research`, `Portfolio Analysis`, `Comprehensive Investment Research`).
3. Bind relevant registered companies, portfolios, tickers, reporting period, currency, and validated evidence records.
4. Review the planned agent DAG preview and submit.

## 3. Monitor Execution & Inspect QA

1. On `/research/[runId]`, observe live agent progress (`bounded polling` stops automatically when completed) and event sequence traces.
2. Review overall QA status (`QA Passed`, `QA Warnings`, or `QA Failed`) or open `/qa` to examine blocking quality gates, guardrail policies, and benchmark regression suites.

## 4. Review, Verify, Export & Share Reports

1. Click **Generate Report** or **View Research Report** to open `/reports/[reportId]`.
2. Navigate sections 1–13 using the left outline, inspect financial ratio tables and persisted trend charts, and click **Inspect Evidence** on any Key Finding to verify source provenance (`/evidence/[evidenceId]`).
3. If QA failed, the report displays a **DIAGNOSTIC DRAFT ONLY** warning and locks standard exports until diagnostic acknowledgment is checked.
4. Export verified artifacts as **PDF**, **Markdown**, or **CSV**, share securely with active members of the same workspace, submit analyst feedback, or run an updated iteration (`parent_run_id`).
