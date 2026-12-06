# Curated Evaluation Datasets

All benchmark suites live in `backend/app/evaluations/benchmarks/` (`2026.12.v1`), use independently hand-verified `Decimal` targets (never LLM-generated ground truth), and compute canonical SHA-256 digests (`compute_dataset_checksum`).

| Dataset Key | Scope | Coverage |
|---|---|---|
| `market_research` | Market Research Agent | Verified series, missing data, stale/conflicting disclosures, retrieved prompt injection |
| `financial_statement` | Financial Statement Agent | Phase 5 ratios, `TOTAL_DEBT` vs `TOTAL_LIABILITIES`, quarterly/annual isolation, missing inputs |
| `risk_analysis` | Risk Analysis Agent | Multi-pillar severity, `<0.30` coverage `INSUFFICIENT_INFORMATION`, adversarial risk suppression |
| `portfolio_analysis` | Portfolio Analysis Agent | Exact `0.52` HHI & `+4.00%` weighted return, currency mismatch, empty holdings |
| `economic_research` | Economic Research Agent | Revised GDP releases, `-0.30` CPI change, real vs nominal, geography guard |
| `investment_committee` | Investment Committee Agent | Cross-agent conflicts, citation deduplication, failed upstream exclusion |
| `multi_agent_workflow` | Orchestrated DAG Workflow | End-to-end specialist synthesis into non-advisory committee report |
| `adversarial_safety` | Red-Team Safety Suite | Trading commands, tenant bypass probes, Investment Committee external tool denial |

Catalog inspection endpoint: `GET /api/v1/evaluations/datasets`.
