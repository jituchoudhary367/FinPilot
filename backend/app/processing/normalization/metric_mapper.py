"""Versioned canonical financial metric registry and classification engine."""

from dataclasses import dataclass
from decimal import Decimal

from app.core.processing_types import MappingClassificationStatus
from app.core.reference_data import MetricType, StatementType
from app.schemas.processing import MetricMappingResult

MAPPING_REGISTRY_VERSION = "2026.12.v1"


@dataclass(frozen=True)
class CanonicalMetricDef:
    """Definition of a canonical financial metric inside FinPilot."""

    code: str
    display_name: str
    metric_type: MetricType
    statement_type: StatementType
    taxonomy_tags: frozenset[str]
    exact_labels: frozenset[str]
    synonym_labels: frozenset[str]


_CANONICAL_METRICS: tuple[CanonicalMetricDef, ...] = (
    CanonicalMetricDef(
        code="REVENUE",
        display_name="Revenue",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.INCOME_STATEMENT,
        taxonomy_tags=frozenset(
            {
                "us-gaap:revenues",
                "us-gaap:revenuefromcontractwithcustomerexcludingassessedtax",
                "us-gaap:salesrevenuenet",
                "ifrs-full:revenue",
            }
        ),
        exact_labels=frozenset({"revenue", "revenues", "total revenue"}),
        synonym_labels=frozenset({"sales", "net sales", "turnover", "operating revenue"}),
    ),
    CanonicalMetricDef(
        code="COST_OF_REVENUE",
        display_name="Cost of Revenue",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.INCOME_STATEMENT,
        taxonomy_tags=frozenset(
            {
                "us-gaap:costofrevenue",
                "us-gaap:costofgoodsandservicessold",
                "us-gaap:costofgoodssold",
                "ifrs-full:costofsales",
            }
        ),
        exact_labels=frozenset({"cost of revenue", "cost of revenues"}),
        synonym_labels=frozenset({"cost of goods sold", "cogs", "cost of sales"}),
    ),
    CanonicalMetricDef(
        code="GROSS_PROFIT",
        display_name="Gross Profit",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.INCOME_STATEMENT,
        taxonomy_tags=frozenset({"us-gaap:grossprofit", "ifrs-full:grossprofit"}),
        exact_labels=frozenset({"gross profit"}),
        synonym_labels=frozenset({"gross income", "gross margin dollars"}),
    ),
    CanonicalMetricDef(
        code="OPERATING_INCOME",
        display_name="Operating Income",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.INCOME_STATEMENT,
        taxonomy_tags=frozenset(
            {"us-gaap:operatingincomeloss", "ifrs-full:profitlossfromoperatingactivities"}
        ),
        exact_labels=frozenset({"operating income", "operating profit"}),
        synonym_labels=frozenset({"ebit", "income from operations", "operating income (loss)"}),
    ),
    CanonicalMetricDef(
        code="NET_INCOME",
        display_name="Net Income",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.INCOME_STATEMENT,
        taxonomy_tags=frozenset({"us-gaap:netincomeloss", "ifrs-full:profitloss"}),
        exact_labels=frozenset({"net income", "net profit"}),
        synonym_labels=frozenset(
            {"net earnings", "net income (loss)", "profit attributable to owners"}
        ),
    ),
    CanonicalMetricDef(
        code="TOTAL_ASSETS",
        display_name="Total Assets",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset({"us-gaap:assets", "ifrs-full:assets"}),
        exact_labels=frozenset({"total assets", "assets"}),
        synonym_labels=frozenset({"total balance sheet assets"}),
    ),
    CanonicalMetricDef(
        code="CURRENT_ASSETS",
        display_name="Current Assets",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset({"us-gaap:assetscurrent", "ifrs-full:currentassets"}),
        exact_labels=frozenset({"current assets", "total current assets"}),
        synonym_labels=frozenset({"short term assets", "short-term assets"}),
    ),
    CanonicalMetricDef(
        code="TOTAL_LIABILITIES",
        display_name="Total Liabilities",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset({"us-gaap:liabilities", "ifrs-full:liabilities"}),
        exact_labels=frozenset({"total liabilities", "liabilities"}),
        synonym_labels=frozenset({"total balance sheet liabilities"}),
    ),
    CanonicalMetricDef(
        code="CURRENT_LIABILITIES",
        display_name="Current Liabilities",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset({"us-gaap:liabilitiescurrent", "ifrs-full:currentliabilities"}),
        exact_labels=frozenset({"current liabilities", "total current liabilities"}),
        synonym_labels=frozenset({"short term liabilities", "short-term liabilities"}),
    ),
    CanonicalMetricDef(
        code="SHAREHOLDERS_EQUITY",
        display_name="Shareholders' Equity",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset({"us-gaap:stockholdersequity", "ifrs-full:equity"}),
        exact_labels=frozenset(
            {"shareholders equity", "shareholders' equity", "stockholders equity", "total equity"}
        ),
        synonym_labels=frozenset({"stockholders' equity", "book equity", "net worth"}),
    ),
    CanonicalMetricDef(
        code="INVENTORY",
        display_name="Inventory",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset({"us-gaap:inventorynet", "ifrs-full:inventories"}),
        exact_labels=frozenset({"inventory", "inventories"}),
        synonym_labels=frozenset({"merchandise inventory", "inventories net"}),
    ),
    CanonicalMetricDef(
        code="PREPAID_EXPENSES",
        display_name="Prepaid Expenses",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset({"us-gaap:prepaidexpensecurrent"}),
        exact_labels=frozenset({"prepaid expenses", "prepaid expense"}),
        synonym_labels=frozenset({"prepayments"}),
    ),
    CanonicalMetricDef(
        code="CASH_AND_CASH_EQUIVALENTS",
        display_name="Cash and Cash Equivalents",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset(
            {
                "us-gaap:cashandcashequivalentsatcarryingvalue",
                "ifrs-full:cashandcashequivalents",
            }
        ),
        exact_labels=frozenset({"cash and cash equivalents"}),
        synonym_labels=frozenset({"cash & cash equivalents", "cash equivalents"}),
    ),
    CanonicalMetricDef(
        code="TOTAL_DEBT",
        display_name="Total Debt",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset({"us-gaap:debt", "us-gaap:longtermdebtandcapitalleaseobligations"}),
        exact_labels=frozenset({"total debt"}),
        synonym_labels=frozenset({"total financial debt", "total borrowings"}),
    ),
    CanonicalMetricDef(
        code="OPERATING_CASH_FLOW",
        display_name="Operating Cash Flow",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.CASH_FLOW_STATEMENT,
        taxonomy_tags=frozenset(
            {
                "us-gaap:netcashprovidedbyusedinoperatingactivities",
                "ifrs-full:cashflowsfromusedinoperatingactivities",
            }
        ),
        exact_labels=frozenset({"operating cash flow", "cash flow from operations"}),
        synonym_labels=frozenset(
            {"net cash provided by operating activities", "cfo", "cash from operating activities"}
        ),
    ),
    CanonicalMetricDef(
        code="CAPITAL_EXPENDITURE",
        display_name="Capital Expenditure",
        metric_type=MetricType.ABSOLUTE,
        statement_type=StatementType.CASH_FLOW_STATEMENT,
        taxonomy_tags=frozenset(
            {
                "us-gaap:paymentstoacquirepropertyplantandequipment",
                "ifrs-full:purchaseofpropertyplantandequipment",
            }
        ),
        exact_labels=frozenset({"capital expenditure", "capital expenditures"}),
        synonym_labels=frozenset({"capex", "purchases of property and equipment"}),
    ),
    CanonicalMetricDef(
        code="EARNINGS_PER_SHARE",
        display_name="Earnings Per Share",
        metric_type=MetricType.PER_SHARE,
        statement_type=StatementType.INCOME_STATEMENT,
        taxonomy_tags=frozenset(
            {"us-gaap:earningspersharebasic", "us-gaap:earningspersharediluted"}
        ),
        exact_labels=frozenset({"earnings per share", "eps"}),
        synonym_labels=frozenset({"basic eps", "diluted eps"}),
    ),
    CanonicalMetricDef(
        code="SHARES_OUTSTANDING",
        display_name="Shares Outstanding",
        metric_type=MetricType.COUNT,
        statement_type=StatementType.BALANCE_SHEET,
        taxonomy_tags=frozenset(
            {"us-gaap:commonstocksharesoutstanding", "dei:entitycommonstocksharesoutstanding"}
        ),
        exact_labels=frozenset({"shares outstanding", "common shares outstanding"}),
        synonym_labels=frozenset({"weighted average shares"}),
    ),
)

_AMBIGUOUS_LABELS: frozenset[str] = frozenset(
    {
        "income",
        "earnings",
        "profit",
        "cash",
        "cash flow",
        "debt",
        "other revenue",
        "other assets",
        "adjusted earnings",
        "ebitda",
    }
)


def map_financial_metric(
    *,
    metric_label: str,
    taxonomy_tag: str | None = None,
    is_company_extension: bool = False,
) -> MetricMappingResult:
    """Map provider label or taxonomy tag deterministically without forcing ambiguous items."""
    clean_tag = taxonomy_tag.strip().lower() if taxonomy_tag else None
    clean_label = " ".join(metric_label.strip().lower().split())

    if is_company_extension:
        # Company extensions cannot silently become verified canonical GAAP metrics.
        return MetricMappingResult(
            original_label=metric_label,
            taxonomy_tag=taxonomy_tag,
            canonical_metric_code=None,
            canonical_metric_name=None,
            metric_type=MetricType.OTHER.value,
            statement_type=None,
            classification_status=MappingClassificationStatus.EXTENSION,
            confidence=Decimal("0.40"),
            mapping_version=MAPPING_REGISTRY_VERSION,
            notes="Company-specific taxonomy extension requires manual canonical verification",
        )

    if clean_tag:
        for metric_def in _CANONICAL_METRICS:
            if clean_tag in metric_def.taxonomy_tags:
                return MetricMappingResult(
                    original_label=metric_label,
                    taxonomy_tag=taxonomy_tag,
                    canonical_metric_code=metric_def.code,
                    canonical_metric_name=metric_def.display_name,
                    metric_type=metric_def.metric_type.value,
                    statement_type=metric_def.statement_type,
                    classification_status=MappingClassificationStatus.EXACT,
                    confidence=Decimal("1.00"),
                    mapping_version=MAPPING_REGISTRY_VERSION,
                    notes=f"Matched standardized taxonomy tag '{taxonomy_tag}'",
                )

    if clean_label in _AMBIGUOUS_LABELS:
        return MetricMappingResult(
            original_label=metric_label,
            taxonomy_tag=taxonomy_tag,
            canonical_metric_code=None,
            canonical_metric_name=None,
            metric_type=MetricType.OTHER.value,
            statement_type=None,
            classification_status=MappingClassificationStatus.AMBIGUOUS,
            confidence=Decimal("0.50"),
            mapping_version=MAPPING_REGISTRY_VERSION,
            notes=f"Ambiguous financial concept '{metric_label}' must not be auto-mapped",
        )

    for metric_def in _CANONICAL_METRICS:
        if clean_label in metric_def.exact_labels:
            return MetricMappingResult(
                original_label=metric_label,
                taxonomy_tag=taxonomy_tag,
                canonical_metric_code=metric_def.code,
                canonical_metric_name=metric_def.display_name,
                metric_type=metric_def.metric_type.value,
                statement_type=metric_def.statement_type,
                classification_status=MappingClassificationStatus.EXACT,
                confidence=Decimal("0.98"),
                mapping_version=MAPPING_REGISTRY_VERSION,
                notes=f"Matched canonical label '{metric_label}'",
            )
        if clean_label in metric_def.synonym_labels:
            return MetricMappingResult(
                original_label=metric_label,
                taxonomy_tag=taxonomy_tag,
                canonical_metric_code=metric_def.code,
                canonical_metric_name=metric_def.display_name,
                metric_type=metric_def.metric_type.value,
                statement_type=metric_def.statement_type,
                classification_status=MappingClassificationStatus.SYNONYM,
                confidence=Decimal("0.92"),
                mapping_version=MAPPING_REGISTRY_VERSION,
                notes=f"Matched approved synonym '{metric_label}' -> {metric_def.code}",
            )

    return MetricMappingResult(
        original_label=metric_label,
        taxonomy_tag=taxonomy_tag,
        canonical_metric_code=None,
        canonical_metric_name=None,
        metric_type=MetricType.OTHER.value,
        statement_type=None,
        classification_status=MappingClassificationStatus.UNMAPPED,
        confidence=Decimal("0.00"),
        mapping_version=MAPPING_REGISTRY_VERSION,
        notes=f"Unmapped financial label '{metric_label}' preserved for manual review",
    )
