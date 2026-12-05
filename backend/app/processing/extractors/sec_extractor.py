"""SEC EDGAR & standardized regulatory filing extractor."""

from typing import Any

from app.core.processing_types import ProcessingDomain
from app.core.reference_data import StatementType
from app.processing.extractors.base import BaseExtractor
from app.processing.parsers.period_parser import parse_date_strict
from app.schemas.processing import ExtractedFinancialFact, ExtractionBatchResult

_STANDARD_NAMESPACES = frozenset({"us-gaap", "ifrs-full", "dei", "srt"})

_TAG_TO_STATEMENT: dict[str, StatementType] = {
    "revenues": StatementType.INCOME_STATEMENT,
    "revenuefromcontractwithcustomerexcludingassessedtax": StatementType.INCOME_STATEMENT,
    "salesrevenuenet": StatementType.INCOME_STATEMENT,
    "costofrevenue": StatementType.INCOME_STATEMENT,
    "costofgoodsandservicessold": StatementType.INCOME_STATEMENT,
    "grossprofit": StatementType.INCOME_STATEMENT,
    "operatingincomeloss": StatementType.INCOME_STATEMENT,
    "netincomeloss": StatementType.INCOME_STATEMENT,
    "earningspersharebasic": StatementType.INCOME_STATEMENT,
    "earningspersharediluted": StatementType.INCOME_STATEMENT,
    "assets": StatementType.BALANCE_SHEET,
    "assetscurrent": StatementType.BALANCE_SHEET,
    "liabilities": StatementType.BALANCE_SHEET,
    "liabilitiescurrent": StatementType.BALANCE_SHEET,
    "stockholdersequity": StatementType.BALANCE_SHEET,
    "cashandcashequivalentsatcarryingvalue": StatementType.BALANCE_SHEET,
    "longtermdebt": StatementType.BALANCE_SHEET,
    "shorttermborrowings": StatementType.BALANCE_SHEET,
    "inventorynet": StatementType.BALANCE_SHEET,
    "netcashprovidedbyusedinoperatingactivities": StatementType.CASH_FLOW_STATEMENT,
    "paymentstoacquirepropertyplantandequipment": StatementType.CASH_FLOW_STATEMENT,
}


def _infer_statement_type(tag: str | None, explicit: Any) -> StatementType | None:
    if isinstance(explicit, str) and explicit.strip():
        try:
            return StatementType(explicit.strip().lower())
        except ValueError:
            return None
    if tag:
        short = tag.split(":", 1)[-1].strip().lower()
        return _TAG_TO_STATEMENT.get(short)
    return None


def _split_taxonomy(
    raw_tag: str | None, explicit_ns: str | None
) -> tuple[str | None, str | None, bool]:
    if raw_tag and ":" in raw_tag:
        ns, concept = raw_tag.split(":", 1)
        ns_clean = ns.strip().lower()
        is_ext = ns_clean not in _STANDARD_NAMESPACES
        return raw_tag.strip(), ns_clean, is_ext
    ns_clean = explicit_ns.strip().lower() if explicit_ns else None
    is_ext = bool(ns_clean and ns_clean not in _STANDARD_NAMESPACES)
    return (raw_tag.strip() if raw_tag else None), ns_clean, is_ext


class SECExtractor(BaseExtractor):
    """Extracts SEC filing facts preserving accession, form, taxonomy, and extension status."""

    domain = ProcessingDomain.SEC_FINANCIALS

    def extract(self, payload: dict[str, Any], *, provider_code: str) -> ExtractionBatchResult:
        del provider_code
        batch = ExtractionBatchResult(domain=self.domain)
        cik = str(payload["cik"]) if payload.get("cik") is not None else None
        entity_name = payload.get("entityName") or payload.get("entity_name")
        default_accession = payload.get("accession_number") or payload.get("accn")
        default_form = payload.get("form_type") or payload.get("form")
        default_filing_date = parse_date_strict(payload.get("filing_date") or payload.get("filed"))
        default_pub_date = parse_date_strict(payload.get("publication_date")) or default_filing_date
        default_currency = payload.get("currency")

        # Shape 1: Normalized list under "facts" (list[dict]) or "filings"
        raw_facts_list = payload.get("facts_list")
        if isinstance(payload.get("facts"), list):
            raw_facts_list = payload["facts"]

        if isinstance(raw_facts_list, list):
            for idx, item in enumerate(raw_facts_list):
                if not isinstance(item, dict):
                    batch.record_errors.append(
                        {"index": idx, "error": "SEC fact entry must be a JSON object"}
                    )
                    continue
                tag, ns, is_ext = _split_taxonomy(
                    item.get("taxonomy_tag") or item.get("tag"),
                    item.get("taxonomy_namespace") or item.get("taxonomy"),
                )
                label = item.get("metric_label") or item.get("label") or tag
                if not label or "value" not in item:
                    batch.record_errors.append(
                        {"index": idx, "error": "Missing metric_label/tag or value in SEC fact"}
                    )
                    continue
                p_start = parse_date_strict(item.get("period_start") or item.get("start"))
                p_end = parse_date_strict(item.get("period_end") or item.get("end"))
                f_date = (
                    parse_date_strict(item.get("filing_date") or item.get("filed"))
                    or default_filing_date
                )
                pub_date = (
                    parse_date_strict(item.get("publication_date")) or f_date or default_pub_date
                )
                batch.financial_facts.append(
                    ExtractedFinancialFact(
                        metric_label=str(label),
                        taxonomy_tag=tag,
                        taxonomy_namespace=ns,
                        is_company_extension=bool(item.get("is_company_extension", is_ext)),
                        statement_type=_infer_statement_type(tag, item.get("statement_type")),
                        value_raw=item.get("value"),
                        unit_raw=item.get("unit") or item.get("unit_raw"),
                        currency_raw=item.get("currency") or default_currency,
                        reporting_period_type=item.get("reporting_period_type"),
                        fiscal_year=item.get("fiscal_year") or item.get("fy"),
                        fiscal_period=item.get("fiscal_period") or item.get("fp"),
                        period_start=p_start,
                        period_end=p_end,
                        filing_date=f_date,
                        publication_date=pub_date,
                        accession_number=item.get("accession_number")
                        or item.get("accn")
                        or default_accession,
                        form_type=item.get("form_type") or item.get("form") or default_form,
                        frame=item.get("frame"),
                        cik=str(item.get("cik") or cik) if (item.get("cik") or cik) else None,
                        entity_name=item.get("entity_name") or entity_name,
                        sign_convention=item.get("sign_convention", "as_reported"),
                        methodology_notes=item.get("methodology_notes"),
                        is_ytd=bool(item.get("is_ytd", False)),
                        raw_context={"index": idx},
                    )
                )
            return batch

        # Shape 2: Official SEC CompanyFacts nested JSON (facts.<ns>.<concept>.units.<unit>)
        facts_map = payload.get("facts")
        if isinstance(facts_map, dict):
            idx = 0
            for ns_key, concepts in facts_map.items():
                if not isinstance(concepts, dict):
                    batch.record_errors.append(
                        {
                            "namespace": ns_key,
                            "error": "SEC taxonomy namespace block must be an object",
                        }
                    )
                    continue
                ns_clean = str(ns_key).strip().lower()
                is_ext = ns_clean not in _STANDARD_NAMESPACES
                for concept_name, concept_body in concepts.items():
                    if not isinstance(concept_body, dict) or not isinstance(
                        concept_body.get("units"), dict
                    ):
                        batch.record_errors.append(
                            {
                                "taxonomy": f"{ns_clean}:{concept_name}",
                                "error": "Malformed SEC concept missing units map",
                            }
                        )
                        continue
                    full_tag = f"{ns_clean}:{concept_name}"
                    label = str(concept_body.get("label") or concept_name)
                    for unit_key, entries in concept_body["units"].items():
                        if not isinstance(entries, list):
                            continue
                        for entry in entries:
                            if not isinstance(entry, dict) or "val" not in entry:
                                batch.record_errors.append(
                                    {
                                        "index": idx,
                                        "tag": full_tag,
                                        "error": "Malformed SEC fact entry",
                                    }
                                )
                                idx += 1
                                continue
                            f_date = parse_date_strict(entry.get("filed")) or default_filing_date
                            pub_date = f_date or default_pub_date
                            batch.financial_facts.append(
                                ExtractedFinancialFact(
                                    metric_label=label,
                                    taxonomy_tag=full_tag,
                                    taxonomy_namespace=ns_clean,
                                    is_company_extension=is_ext,
                                    statement_type=_infer_statement_type(full_tag, None),
                                    value_raw=entry.get("val"),
                                    unit_raw=str(unit_key),
                                    currency_raw=default_currency,
                                    fiscal_year=entry.get("fy"),
                                    fiscal_period=entry.get("fp"),
                                    period_start=parse_date_strict(entry.get("start")),
                                    period_end=parse_date_strict(entry.get("end")),
                                    filing_date=f_date,
                                    publication_date=pub_date,
                                    accession_number=entry.get("accn") or default_accession,
                                    form_type=entry.get("form") or default_form,
                                    frame=entry.get("frame"),
                                    cik=cik,
                                    entity_name=entity_name,
                                    raw_context={"index": idx, "namespace": ns_clean},
                                )
                            )
                            idx += 1
            return batch

        batch.record_errors.append(
            {"error": "Unrecognized SEC payload structure: expected 'facts' dict or list"}
        )
        return batch
