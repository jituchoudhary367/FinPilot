"""Macroeconomic series extractor supporting FRED, World Bank, and IMF payloads."""

from typing import Any

from app.core.processing_types import ProcessingDomain
from app.processing.extractors.base import BaseExtractor
from app.processing.parsers.period_parser import parse_date_strict
from app.schemas.processing import ExtractedEconomicObservation, ExtractionBatchResult


class EconomicDataExtractor(BaseExtractor):
    """Extracts macroeconomic indicator observations preserving revision and release dates."""

    domain = ProcessingDomain.ECONOMIC_DATA

    def extract(self, payload: dict[str, Any], *, provider_code: str) -> ExtractionBatchResult:
        del provider_code
        batch = ExtractionBatchResult(domain=self.domain)
        default_code = payload.get("indicator_code") or payload.get("series_id")
        default_name = payload.get("indicator_name") or payload.get("series_name")
        default_country = payload.get("country_code")
        default_scope = str(payload.get("geographic_scope") or "country")
        default_unit = payload.get("unit")
        default_currency = payload.get("currency")
        default_freq = str(payload.get("frequency") or "quarterly")

        rows = payload.get("observations") or payload.get("series")
        if (
            rows is None
            and "value" in payload
            and (payload.get("observation_period") or payload.get("period"))
        ):
            rows = [payload]

        if not isinstance(rows, list):
            batch.record_errors.append(
                {"error": "Economic payload missing 'observations' list or single observation"}
            )
            return batch

        for idx, item in enumerate(rows):
            if not isinstance(item, dict):
                batch.record_errors.append(
                    {"index": idx, "error": "Economic observation must be an object"}
                )
                continue
            code = item.get("indicator_code") or item.get("series_id") or default_code
            period = item.get("observation_period") or item.get("period") or item.get("date")
            if not code or not period or "value" not in item:
                batch.record_errors.append(
                    {
                        "index": idx,
                        "error": "Economic observation missing indicator_code, period, or value",
                    }
                )
                continue
            rev = item.get("revision_number", 1)
            batch.economic_observations.append(
                ExtractedEconomicObservation(
                    indicator_code=str(code).strip().upper(),
                    indicator_name=str(item.get("indicator_name") or default_name or code),
                    country_code=item.get("country_code") or default_country,
                    geographic_scope=str(item.get("geographic_scope") or default_scope),
                    observation_period=str(period),
                    period_start=parse_date_strict(item.get("period_start")),
                    period_end=parse_date_strict(item.get("period_end")),
                    value_raw=item.get("value"),
                    unit_raw=item.get("unit") or default_unit,
                    currency_raw=item.get("currency") or default_currency,
                    frequency=str(item.get("frequency") or default_freq),
                    publication_date=parse_date_strict(
                        item.get("publication_date") or item.get("release_date")
                    ),
                    revision_number=int(rev) if isinstance(rev, int) and rev >= 1 else 1,
                    methodology_notes=item.get("methodology_notes"),
                )
            )
        return batch
