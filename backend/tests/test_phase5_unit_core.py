"""Unit & benchmark tests for Phase 5 extractors, normalizers, validators, calculations."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from app.core.processing_types import (
    CalculationStatus,
    MappingClassificationStatus,
    ProcessingDomain,
    ReconciliationConflictStatus,
)
from app.models.financial_metric import FinancialMetric
from app.processing.calculations.base import ObservationInput
from app.processing.calculations.calculation_registry import CALCULATION_REGISTRY
from app.processing.extractors.economic_data_extractor import EconomicDataExtractor
from app.processing.extractors.market_data_extractor import MarketDataExtractor
from app.processing.extractors.sec_extractor import SECExtractor
from app.processing.normalization.currency_normalizer import normalize_currency_amount
from app.processing.normalization.financial_normalizer import (
    normalize_financial_fact,
)
from app.processing.normalization.metric_mapper import map_financial_metric
from app.processing.parsers.financial_parser import parse_financial_decimal
from app.processing.parsers.period_parser import parse_period_metadata
from app.processing.reconciliation.conflict_detector import evaluate_metric_conflict
from app.processing.validation.consistency_validator import validate_cross_field_consistency
from app.schemas.processing import ExchangeRateSpec, ExtractedFinancialFact


def test_sec_extractor_nested_and_extension_handling() -> None:
    """SEC extractor handles nested CompanyFacts, extensions, and malformed records."""
    payload = {
        "cik": "0000320193",
        "entityName": "Acme Corp",
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "label": "Revenues",
                    "units": {
                        "USD": [
                            {
                                "val": 1000000,
                                "fy": 2025,
                                "fp": "FY",
                                "start": "2025-01-01",
                                "end": "2025-12-31",
                                "filed": "2026-02-01",
                                "accn": "0000320193-26-000010",
                                "form": "10-K",
                            }
                        ]
                    },
                },
                "MalformedConcept": {"label": "Broken"},
            },
            "acme": {
                "CustomBacklog": {
                    "label": "Custom Backlog",
                    "units": {
                        "USD": [
                            {
                                "val": 50000,
                                "fy": 2025,
                                "fp": "FY",
                                "start": "2025-01-01",
                                "end": "2025-12-31",
                                "filed": "2026-02-01",
                            }
                        ]
                    },
                }
            },
        },
    }
    batch = SECExtractor().extract(payload, provider_code="SEC_EDGAR")
    assert len(batch.financial_facts) == 2
    assert len(batch.record_errors) == 1
    gaap_fact = next(f for f in batch.financial_facts if f.taxonomy_namespace == "us-gaap")
    ext_fact = next(f for f in batch.financial_facts if f.taxonomy_namespace == "acme")
    assert gaap_fact.is_company_extension is False
    assert ext_fact.is_company_extension is True
    assert gaap_fact.accession_number == "0000320193-26-000010"


def test_market_and_economic_extractors_reject_malformed_records() -> None:
    """Market & Economic extractors preserve valid items and report malformed rows cleanly."""
    mkt_batch = MarketDataExtractor().extract(
        {
            "ticker": "MSFT",
            "currency": "USD",
            "bars": [
                {
                    "timestamp": "2026-02-01T16:00:00Z",
                    "open": "400",
                    "high": "410",
                    "low": "399",
                    "close": "408",
                    "volume": "25000",
                },
                {"timestamp": "2026-02-02T16:00:00Z", "open": "408"},
            ],
        },
        provider_code="ALPHA_VANTAGE",
    )
    assert len(mkt_batch.market_observations) == 1
    assert len(mkt_batch.record_errors) == 1

    econ_batch = EconomicDataExtractor().extract(
        {
            "indicator_code": "CPI",
            "observations": [
                {"observation_period": "2025-Q4", "value": "3.1", "unit": "percent"},
                {"value": "bad"},
            ],
        },
        provider_code="FRED",
    )
    assert len(econ_batch.economic_observations) == 1
    assert len(econ_batch.record_errors) == 1


def test_metric_mapper_canonical_and_ambiguous_rules() -> None:
    """Metric mapper enforces canonical precision and marks ambiguous/unmapped/extensions safely."""
    exact = map_financial_metric(
        metric_label="Revenues",
        taxonomy_tag="us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
    )
    assert exact.canonical_metric_code == "REVENUE"
    assert exact.classification_status == MappingClassificationStatus.EXACT

    synonym = map_financial_metric(metric_label="Net Sales")
    assert synonym.canonical_metric_code == "REVENUE"
    assert synonym.classification_status == MappingClassificationStatus.SYNONYM

    ambiguous = map_financial_metric(metric_label="Adjusted Earnings")
    assert ambiguous.canonical_metric_code is None
    assert ambiguous.classification_status == MappingClassificationStatus.AMBIGUOUS

    ext = map_financial_metric(
        metric_label="Proprietary Backlog",
        taxonomy_tag="acme:ProprietaryBacklog",
        is_company_extension=True,
    )
    assert ext.classification_status == MappingClassificationStatus.EXTENSION
    assert ext.canonical_metric_code is None

    unmapped = map_financial_metric(metric_label="NonStandard Footnote Metric XYZ")
    assert unmapped.classification_status == MappingClassificationStatus.UNMAPPED


def test_normalization_decimal_units_signs_periods_and_historical_fx() -> None:
    """Verify parentheses negatives, unit scaling, YTD rejection, and historical FX rules."""
    dec_val, sign_tx, err = parse_financial_decimal("(1,250.75)")
    assert err is None
    assert dec_val == Decimal("-1250.75")
    assert sign_tx == "parentheses_negative"

    # Reject YTD being mislabeled as quarterly
    _, _, _, is_ytd, p_errs = parse_period_metadata(
        reporting_period_type="quarterly",
        fiscal_year=2025,
        fiscal_period="Q2_YTD",
        period_start=date(2025, 1, 1),
        period_end=date(2025, 6, 30),
    )
    assert is_ytd is True
    assert len(p_errs) >= 1

    # Currency normalization requires explicit historical rate matching observation date
    _, _, _, fx_missing_err = normalize_currency_amount(
        value=Decimal("100"),
        original_currency="EUR",
        target_currency="USD",
        exchange_rate=None,
        observation_date=date(2025, 12, 31),
    )
    assert fx_missing_err is not None

    stale_fx = ExchangeRateSpec(
        from_currency="EUR",
        to_currency="USD",
        rate=Decimal("1.10"),
        observation_date=date(2026, 12, 1),
        source="FRED",
        methodology="spot",
    )
    _, _, _, fx_stale_err = normalize_currency_amount(
        value=Decimal("100"),
        original_currency="EUR",
        target_currency="USD",
        exchange_rate=stale_fx,
        observation_date=date(2025, 12, 31),
    )
    assert fx_stale_err is not None

    historical_fx = ExchangeRateSpec(
        from_currency="EUR",
        to_currency="USD",
        rate=Decimal("1.08"),
        observation_date=date(2025, 12, 31),
        source="FRED DEXUSEU",
        methodology="period_end_spot",
    )
    fact = ExtractedFinancialFact(
        metric_label="Revenue",
        taxonomy_tag="us-gaap:Revenues",
        value_raw="500",
        unit_raw="EUR_millions",
        currency_raw="EUR",
        reporting_period_type="annual",
        fiscal_year=2025,
        fiscal_period="FY",
        period_start=date(2025, 1, 1),
        period_end=date(2025, 12, 31),
        publication_date=date(2026, 2, 1),
    )
    norm = normalize_financial_fact(
        fact,
        domain=ProcessingDomain.SEC_FINANCIALS,
        target_currency="USD",
        exchange_rate=historical_fx,
    )
    assert norm.normalization_errors == []
    assert norm.normalized_value == Decimal("540000000.00")
    assert norm.normalized_currency == "USD"
    assert norm.normalized_unit == "currency"
    assert norm.fx_rate_used == Decimal("1.08")


def test_layered_validators_warnings_vs_errors_and_reconciliation() -> None:
    """Verify validation warning vs error classification and conflict detection rules."""
    # Accounting identity tolerance: 5% mismatch produces WARNING (not invalid rejection!)
    rev = normalize_financial_fact(
        ExtractedFinancialFact(
            metric_label="Revenue",
            taxonomy_tag="us-gaap:Revenues",
            value_raw="1000",
            unit_raw="USD_millions",
            reporting_period_type="annual",
            fiscal_year=2025,
            fiscal_period="FY",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            publication_date=date(2026, 2, 1),
        ),
        domain=ProcessingDomain.SEC_FINANCIALS,
    )
    cogs = normalize_financial_fact(
        ExtractedFinancialFact(
            metric_label="Cost of Revenue",
            taxonomy_tag="us-gaap:CostOfRevenue",
            value_raw="600",
            unit_raw="USD_millions",
            reporting_period_type="annual",
            fiscal_year=2025,
            fiscal_period="FY",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            publication_date=date(2026, 2, 1),
        ),
        domain=ProcessingDomain.SEC_FINANCIALS,
    )
    gp = normalize_financial_fact(
        ExtractedFinancialFact(
            metric_label="Gross Profit",
            taxonomy_tag="us-gaap:GrossProfit",
            value_raw="350",
            unit_raw="USD_millions",
            reporting_period_type="annual",
            fiscal_year=2025,
            fiscal_period="FY",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            publication_date=date(2026, 2, 1),
        ),
        domain=ProcessingDomain.SEC_FINANCIALS,
    )
    _, issues = validate_cross_field_consistency(gp, [rev, cogs, gp])
    assert any(i.severity == "warning" for i in issues)
    assert not any(i.severity == "error" for i in issues)

    # Reconciliation: competing sources must NOT average and must emit UNRESOLVED_CONFLICT
    src_a = uuid4()
    src_b = uuid4()
    existing_fm = FinancialMetric(
        id=uuid4(),
        workspace_id=uuid4(),
        company_id=uuid4(),
        metric_code="REVENUE",
        metric_name="Revenue",
        metric_type="absolute",
        value=Decimal("1000000000"),
        original_value=Decimal("1000"),
        unit="currency",
        currency="USD",
        period_start=date(2025, 1, 1),
        period_end=date(2025, 12, 31),
        reporting_period_type="annual",
        source_id=src_a,
    )
    conflict = evaluate_metric_conflict(
        candidate=rev,
        candidate_source_id=src_b,
        candidate_metric_id=uuid4(),
        existing_rows=[
            FinancialMetric(
                id=existing_fm.id,
                workspace_id=existing_fm.workspace_id,
                company_id=existing_fm.company_id,
                metric_code="REVENUE",
                metric_name="Revenue",
                metric_type="absolute",
                value=Decimal("995000000"),
                unit="currency",
                currency="USD",
                period_start=date(2025, 1, 1),
                period_end=date(2025, 12, 31),
                reporting_period_type="annual",
                source_id=src_a,
            )
        ],
    )
    assert conflict.conflict_status == ReconciliationConflictStatus.UNRESOLVED_CONFLICT
    assert conflict.selected_observation_id is None


def test_deterministic_benchmark_financial_calculations() -> None:
    """Verify all 13 benchmark financial calculations match hand-verified Decimal figures."""
    p_start = date(2025, 1, 1)
    p_end = date(2025, 12, 31)
    open_start = date(2024, 1, 1)
    open_end = date(2024, 12, 31)

    def _obs(
        role: str,
        code: str,
        val: str,
        *,
        unit: str = "currency",
        ccy: str | None = "USD",
        ps: date | None = p_start,
        pe: date | None = p_end,
        pt: str = "annual",
        ts: datetime | None = None,
    ) -> ObservationInput:
        return ObservationInput(
            observation_id=uuid4(),
            role=role,
            metric_code=code,
            value=Decimal(val),
            unit=unit,
            currency=ccy,
            reporting_period_type=pt,
            period_start=ps,
            period_end=pe,
            observation_timestamp=ts,
        )

    fy25 = {
        "revenue": _obs("revenue", "REVENUE", "1000"),
        "gross_profit": _obs("gross_profit", "GROSS_PROFIT", "420"),
        "operating_income": _obs("operating_income", "OPERATING_INCOME", "250"),
        "net_income": _obs("net_income", "NET_INCOME", "180"),
        "total_assets": _obs("total_assets", "TOTAL_ASSETS", "2200"),
        "total_assets_opening": _obs(
            "total_assets_opening", "TOTAL_ASSETS", "1800", ps=open_start, pe=open_end
        ),
        "total_assets_closing": _obs("total_assets_closing", "TOTAL_ASSETS", "2200"),
        "current_assets": _obs("current_assets", "CURRENT_ASSETS", "500"),
        "current_liabilities": _obs("current_liabilities", "CURRENT_LIABILITIES", "250"),
        "inventory": _obs("inventory", "INVENTORY", "100"),
        "prepaid_expenses": _obs("prepaid_expenses", "PREPAID_EXPENSES", "25"),
        "total_debt": _obs("total_debt", "TOTAL_DEBT", "300"),
        "shareholders_equity": _obs("shareholders_equity", "SHAREHOLDERS_EQUITY", "1100"),
        "shareholders_equity_opening": _obs(
            "shareholders_equity_opening",
            "SHAREHOLDERS_EQUITY",
            "900",
            ps=open_start,
            pe=open_end,
        ),
        "shareholders_equity_closing": _obs(
            "shareholders_equity_closing", "SHAREHOLDERS_EQUITY", "1100"
        ),
        "operating_cash_flow": _obs("operating_cash_flow", "OPERATING_CASH_FLOW", "320"),
        "capital_expenditure": _obs("capital_expenditure", "CAPITAL_EXPENDITURE", "80"),
        "shares_outstanding": _obs(
            "shares_outstanding", "SHARES_OUTSTANDING", "60", unit="shares", ccy=None
        ),
        "earnings_per_share": _obs("earnings_per_share", "EARNINGS_PER_SHARE", "3.00"),
        "market_price": _obs(
            "market_price",
            "MARKET_CLOSE_PRICE",
            "45.00",
            pt="daily",
            ps=None,
            pe=None,
            ts=datetime(2026, 2, 5, 16, 0, tzinfo=UTC),
        ),
    }

    expected: dict[str, tuple[Decimal, str]] = {
        "gross_profit_margin": (Decimal("42.000000"), "percent"),
        "operating_margin": (Decimal("25.000000"), "percent"),
        "net_profit_margin": (Decimal("18.000000"), "percent"),
        "return_on_assets": (Decimal("9.000000"), "percent"),
        "return_on_equity": (Decimal("18.000000"), "percent"),
        "current_ratio": (Decimal("2.000000"), "ratio"),
        "quick_ratio": (Decimal("1.500000"), "ratio"),
        "debt_to_equity": (Decimal("0.272727"), "ratio"),
        "debt_to_assets": (Decimal("0.136364"), "ratio"),
        "asset_turnover": (Decimal("0.500000"), "ratio"),
        "free_cash_flow": (Decimal("240.000000"), "currency"),
        "earnings_per_share": (Decimal("3.000000"), "currency"),
        "price_to_earnings": (Decimal("15.000000"), "ratio"),
    }

    for metric_name, (exp_val, exp_unit) in expected.items():
        res = CALCULATION_REGISTRY[metric_name].evaluator(fy25, "standard")
        assert res.status == CalculationStatus.VALID, f"{metric_name}: {res.error_message}"
        assert res.output_value == exp_val, f"{metric_name} mismatch"
        assert res.output_unit == exp_unit

    # Failure checks: zero denominator, missing inputs, period & currency mismatch
    zero_rev = {**fy25, "revenue": _obs("revenue", "REVENUE", "0")}
    assert (
        CALCULATION_REGISTRY["gross_profit_margin"].evaluator(zero_rev, "standard").status
        == CalculationStatus.ZERO_DENOMINATOR
    )
    assert (
        CALCULATION_REGISTRY["current_ratio"].evaluator({}, "standard").status
        == CalculationStatus.UNAVAILABLE
    )
    q_vs_fy = {
        **fy25,
        "gross_profit": _obs(
            "gross_profit",
            "GROSS_PROFIT",
            "100",
            pt="quarterly",
            ps=date(2025, 10, 1),
            pe=date(2025, 12, 31),
        ),
    }
    assert (
        CALCULATION_REGISTRY["gross_profit_margin"].evaluator(q_vs_fy, "standard").status
        == CalculationStatus.INCOMPATIBLE_PERIODS
    )
    eur_vs_usd = {**fy25, "revenue": _obs("revenue", "REVENUE", "1000", ccy="EUR")}
    assert (
        CALCULATION_REGISTRY["gross_profit_margin"].evaluator(eur_vs_usd, "standard").status
        == CalculationStatus.CURRENCY_MISMATCH
    )
    neg_eps = {
        **fy25,
        "earnings_per_share": _obs("earnings_per_share", "EARNINGS_PER_SHARE", "-1.50"),
    }
    assert (
        CALCULATION_REGISTRY["price_to_earnings"].evaluator(neg_eps, "standard").status
        == CalculationStatus.INVALID_INPUT
    )
    # Prevent using same or inverted closing period as opening period in average balances
    bad_avg = {
        **fy25,
        "total_assets_opening": _obs("total_assets_opening", "TOTAL_ASSETS", "1800"),
    }
    assert (
        CALCULATION_REGISTRY["return_on_assets"].evaluator(bad_avg, "standard").status
        == CalculationStatus.INCOMPATIBLE_PERIODS
    )
