# Report Export Architecture & Security

FinPilot exports immutable report versions into PDF, Markdown, and formula-safe CSV formats through `POST /api/v1/reports/{report_id}/export`.

## Supported Formats

- **PDF (`fpdf2`)**: Institutional multi-page PDF featuring a cover metadata block, diagnostic banner when QA failed, Table of Contents, page numbering (`Page X/Y`), financial ratios table, risk register, QA gate outcomes, and Evidence Appendix (`application/pdf`).
- **Markdown**: Clean UTF-8 Markdown (`text/markdown`) preserving all 13 sections, tables, non-advisory notice, and source attribution.
- **CSV Tables (`dataset_key`)**: Supports structured extraction of `financial_metrics`, `historical_observations`, `portfolio_holdings`, `risk_register`, `economic_indicators`, and `findings` (`text/csv`).

## Security Controls

- **CSV Formula Injection Neutralization**: Cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` are prefixed with `'` (`_csv_safe_cell`) before serialization.
- **QA Export Gate**: Reports with `failed` QA status return HTTP `422` (`report_qa_failed_export_blocked`) unless `allow_failed_diagnostic=true` is explicitly provided, in which case exported PDF/Markdown artifacts include a visible `[FAILED QA] DIAGNOSTIC DRAFT` warning.
- **Filename & Audit Trail**: Filenames are sanitized cleanly (`sanitize_filename`), SHA-256 digests (`compute_sha256`) and byte counts are persisted in `report_exports` and logged to workspace audit events. Only `member`, `admin`, and `owner` roles hold `report:export`.
