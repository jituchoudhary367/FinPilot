# Guardrails Architecture

## Overview

FinPilot enforces safety, provenance, financial data integrity, and authorization rules in backend Python services via `GuardrailsEngine` (`backend/app/guardrails/core/engine.py`), independent of LLM prompting.

## Lifecycle Enforcement Points

| Stage | Backend Entrypoint | Enforced Controls |
|---|---|---|
| Input | `research_orchestration_service.create_research_run` | Objective scope (`>=5` chars), prohibited brokerage/trading commands (`PROHIBITED_TRADING_OR_BYPASS_REQUEST`), tenant/evidence/calculation ownership, prompt-injection query quarantine (`WARN` + `guardrail_violations` persistence) |
| Execution | `AgentMCPBridge.invoke_tool` | External tool allowlists per `AgentType`, hard deny on `INVESTMENT_COMMITTEE` (`INVESTMENT_COMMITTEE_TOOL_DENIED`), prompt-injection scanning on untrusted retrieved tool payloads |
| Output | `OutputCollector.validate_and_collect` & `ResearchQAEngine` | Base `AgentOutput` & specialist `domain_analysis` Pydantic validation, unknown/foreign citation rejection, ungrounded `observed_fact`/`derived_metric` block, inflated confidence (`>0.85` without refs), trading/advice & secret-leak scanning |

## Persistence

All blocking violations and warnings are persisted to PostgreSQL in the RLS-enforced append-only `guardrail_violations` table and exposed via `GET /api/v1/guardrails/violations`.
