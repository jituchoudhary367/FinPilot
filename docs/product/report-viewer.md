# Interactive Research Report Viewer

The Report Viewer (`/reports/[reportId]`) provides an institutional reading interface across all 13 sections of a `GeneratedReportDocument`.

## Structure & Navigation

A sticky left-hand outline links directly to each section:
1. Cover & Provenance Metadata (generation mode, agent versions, content hash)
2. Executive Summary (overall assessment, strengths, weaknesses, non-advisory notice)
3. Company Overview
4. Industry & Market Analysis (including persisted `MarketData` SVG + table series)
5. Financial Statement Analysis (verified ratio table with formulas, units, currencies, and persisted `FinancialMetric` series)
6. Risk Assessment (multi-pillar risk register)
7. Portfolio Analysis (applicable only when bound to a portfolio; sector bar breakdowns)
8. Economic Context
9. Investment Committee Synthesis (preserving bullish/bearish/neutral arguments and unresolved conflicts)
10. Key Findings (interactive cards with verification badges and Evidence Drawer)
11. Assumptions, Limitations & Unresolved Gaps
12. Research Quality Assurance (QA)
13. Sources & Evidence Appendix

## Safety & Transparency

- **Decision-Support Notice**: Every report renders the non-advisory disclaimer stating outputs are analytical decision support only.
- **Failed QA Alert**: Reports generated from failed QA runs display an alert banner (`DIAGNOSTIC DRAFT ONLY — QA QUALITY GATES FAILED`) and disable standard export buttons until explicit diagnostic acknowledgment.
- **Visual Grounding**: Trend charts render persisted SVG polylines alongside exact numeric data tables preserving reporting dates, units, and currencies.
