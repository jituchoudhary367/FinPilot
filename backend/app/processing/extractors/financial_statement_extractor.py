"""General provider financial statement disclosure extractor."""

from typing import Any

from app.core.processing_types import ProcessingDomain
from app.core.reference_data import StatementType
from app.processing.extractors.base import BaseExtractor
from app.processing.parsers.period_parser import parse_date_strict
from app.schemas.processing import ExtractedFinancialFact, ExtractionBatchResult


class FinancialStatementExtractor(BaseExtractor):
    """Extracts structured financial line items from non-SEC or custom financial disclosures."""

    domain = ProcessingDomain.FINANCIAL_STATEMENTS

    def extract(self, payload: dict[str, Any], *, provider_code: str) -> ExtractionBatchResult:
        del provider_code
        batch = ExtractionBatchResult(domain=self.domain)
        items = payload.get("line_items") or payload.get("items") or payload.get("statements")
        if not isinstance(items, list):
            batch.record_errors.append(
                {"error": "Financial statement payload requires a 'line_items' or 'items' list"}
            )
            return batch

        default_currency = payload.get("currency")
        default_unit = payload.get("unit")
        default_stmt = payload.get("statement_type")
        default_period_type = payload.get("reporting_period_type")
        default_fy = payload.get("fiscal_year")
        default_fp = payload.get("fiscal_period")
        default_start = parse_date_strict(payload.get("period_start"))
        default_end = parse_date_strict(payload.get("period_end"))
        default_pub = parse_date_strict(payload.get("publication_date"))
        default_filing = parse_date_strict(payload.get("filing_date"))

        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                batch.record_errors.append(
                    {"index": idx, "error": "Statement item must be a JSON object"}
                )
                continue
            label = item.get("metric_label") or item.get("name") or item.get("label")
            if not label or "value" not in item:
                batch.record_errors.append(
                    {"index": idx, "error": "Statement item missing label or value"}
                )
                continue
            stmt_raw = item.get("statement_type") or default_stmt
            stmt_val: StatementType | None = None
            if isinstance(stmt_raw, str) and stmt_raw.strip():
                try:
                    stmt_val = StatementType(stmt_raw.strip().lower())
                except ValueError:
                    stmt_val = None
            batch.financial_facts.append(
                ExtractedFinancialFact(
                    metric_label=str(label),
                    taxonomy_tag=item.get("taxonomy_tag"),
                    taxonomy_namespace=item.get("taxonomy_namespace"),
                    is_company_extension=bool(item.get("is_company_extension", False)),
                    statement_type=stmt_val,
                    value_raw=item.get("value"),
                    unit_raw=item.get("unit") or default_unit,
                    currency_raw=item.get("currency") or default_currency,
                    reporting_period_type=item.get("reporting_period_type") or default_period_type,
                    fiscal_year=item.get("fiscal_year") or default_fy,
                    fiscal_period=item.get("fiscal_period") or default_fp,
                    period_start=parse_date_strict(item.get("period_start")) or default_start,
                    period_end=parse_date_strict(item.get("period_end")) or default_end,
                    filing_date=parse_date_strict(item.get("filing_date")) or default_filing,
                    publication_date=parse_date_strict(item.get("publication_date")) or default_pub,
                    accession_number=item.get("accession_number"),
                    form_type=item.get("form_type"),
                    sign_convention=item.get("sign_convention", "as_reported"),
                    methodology_notes=item.get("methodology_notes"),
                    is_ytd=bool(item.get("is_ytd", False)),
                    raw_context={"index": idx},
                )
            )
        return batch
