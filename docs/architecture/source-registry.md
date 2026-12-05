# Source Registry & Trust Classification

## Purpose

The `sources` table (`backend/app/models/source.py`) provides a centralized catalog of financial and macroeconomic data providers so every stored observation can be traced to its origin, trust classification, and licensing constraints.

## Trust Tiers

| Tier | Classification | Examples |
|---|---|---|
| `tier_1` | Official Primary Sources | SEC EDGAR, Federal Reserve / FRED, RBI, official stock exchanges, World Bank, IMF |
| `tier_2` | Reputable Financial Data Providers | Alpha Vantage, Yahoo Finance |
| `tier_3` | Supplementary Sources | Financial news outlets, industry research, company commentary, community adapters |

## Architectural Guardrails

1. **Classification vs Accuracy**: `trust_tier` classifies institutional provenance—not a guarantee that any individual figure is error-free.
2. **Official Providers vs Community Adapters**: `is_official_provider` (`boolean`) and `source_type` (`community_adapter` vs `official_regulator`/`central_bank`) explicitly distinguish first-party official providers from third-party/community MCP adapters hitting official endpoints.
3. **Licensing & Redistribution**: `licensing_notes` and `redistribution_notes` capture commercial and redistribution restrictions explicitly.
4. **Administrative Access Control**: Reading sources (`GET /api/v1/sources`) is available to authenticated users; creating or modifying/deactivating sources (`POST /api/v1/sources`, `PATCH /api/v1/sources/{id}`) requires `Permission.SOURCE_MANAGE` (Owner or Admin only).
5. **Global Definition vs Future Workspace Configs**: `sources` stores global provider metadata only; workspace-specific MCP credentials and API keys remain strictly deferred to later phases.
