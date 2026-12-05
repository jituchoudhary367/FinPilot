"""Orchestrates deterministic normalization across financial, market, and economic batches."""

from decimal import Decimal
from typing import Any

from app.core.processing_types import ProcessingDomain
from app.processing.normalization.currency_normalizer import (
    CURRENCY_NORMALIZER_VERSION,
    normalize_currency_amount,
)
from app.processing.normalization.metric_mapper import map_financial_metric
from app.processing.normalization.unit_normalizer import (
    UNIT_NORMALIZER_VERSION,
    normalize_unit_value,
)
from app.processing.parsers.financial_parser import parse_financial_decimal
from app.processing.parsers.period_parser import parse_datetime_utc, parse_period_metadata
from app.processing.parsers.unit_parser import parse_unit_descriptor
from app.schemas.processing import (
    ExchangeRateSpec,
    ExtractedEconomicObservation,
    ExtractedFinancialFact,
    ExtractedMarketObservation,
    ExtractionBatchResult,
    NormalizedFinancialObservation,
)

NORMALIZER_VERSION = "2026.12.v1"


def normalize_financial_fact(
    fact: ExtractedFinancialFact,
    *,
    domain: ProcessingDomain,
    target_currency: str | None = None,
    exchange_rate: ExchangeRateSpec | None = None,
) -> NormalizedFinancialObservation:
    """Normalize a single extracted SEC or financial statement fact deterministically."""
    errors: list[str] = []
    warnings: list[str] = []
    transformations: list[dict[str, Any]] = []

    mapping = map_financial_metric(
        metric_label=fact.metric_label,
        taxonomy_tag=fact.taxonomy_tag,
        is_company_extension=fact.is_company_extension,
    )

    parsed_val, sign_tx, parse_err = parse_financial_decimal(fact.value_raw)
    if parse_err or parsed_val is None:
        errors.append(parse_err or "Missing numeric value")
        parsed_val = Decimal("0")

    if sign_tx:
        transformations.append(
            {
                "stage": "sign_parser",
                "rule": sign_tx,
                "original_raw": str(fact.value_raw),
                "resulting_value": str(parsed_val),
                "version": NORMALIZER_VERSION,
            }
        )

    effective_val = parsed_val
    sign_note = sign_tx
    if fact.sign_convention == "outflow_positive" and effective_val > 0:
        effective_val = -effective_val
        sign_note = "outflow_positive_negated"
        transformations.append(
            {
                "stage": "sign_convention",
                "rule": "outflow_positive_negated",
                "before": str(parsed_val),
                "after": str(effective_val),
                "version": NORMALIZER_VERSION,
            }
        )

    _, _, implied_ccy, _, _ = parse_unit_descriptor(fact.unit_raw, fact.currency_raw)
    norm_val, orig_unit, norm_unit, unit_formula, unit_err = normalize_unit_value(
        value=effective_val,
        unit_raw=fact.unit_raw,
        currency_raw=implied_ccy or fact.currency_raw,
    )
    if unit_err or norm_val is None:
        errors.append(unit_err or "Unit normalization failed")
        norm_val = effective_val
    elif unit_formula and unit_formula != "identity":
        transformations.append(
            {
                "stage": "unit_normalization",
                "formula": unit_formula,
                "original_unit": orig_unit,
                "normalized_unit": norm_unit,
                "version": UNIT_NORMALIZER_VERSION,
            }
        )

    final_val = norm_val
    final_ccy = implied_ccy
    fx_used: ExchangeRateSpec | None = None
    if norm_unit == "currency" and target_currency:
        converted, out_ccy, fx_spec, fx_err = normalize_currency_amount(
            value=norm_val,
            original_currency=implied_ccy,
            target_currency=target_currency,
            exchange_rate=exchange_rate,
            observation_date=fact.period_end,
        )
        if fx_err:
            errors.append(fx_err)
        elif converted is not None:
            final_val = converted
            final_ccy = out_ccy
            fx_used = fx_spec
            if fx_spec is not None:
                transformations.append(
                    {
                        "stage": "currency_normalization",
                        "from_currency": fx_spec.from_currency,
                        "to_currency": fx_spec.to_currency,
                        "rate": str(fx_spec.rate),
                        "fx_observation_date": fx_spec.observation_date.isoformat(),
                        "fx_source": fx_spec.source,
                        "methodology": fx_spec.methodology,
                        "version": CURRENCY_NORMALIZER_VERSION,
                    }
                )

    period_type, fy, fp, is_ytd, period_errs = parse_period_metadata(
        reporting_period_type=fact.reporting_period_type,
        fiscal_year=fact.fiscal_year,
        fiscal_period=fact.fiscal_period,
        period_start=fact.period_start,
        period_end=fact.period_end,
        is_ytd_flag=fact.is_ytd,
    )
    errors.extend(period_errs)

    resolved_stmt = fact.statement_type or mapping.statement_type
    entity_type = "financial_metric" if mapping.canonical_metric_code else "other"

    return NormalizedFinancialObservation(
        domain=domain,
        entity_type=entity_type,
        metric_mapping=mapping,
        statement_type=resolved_stmt,
        reporting_period_type=period_type,
        fiscal_year=fy,
        fiscal_period=fp,
        period_start=fact.period_start,
        period_end=fact.period_end,
        filing_date=fact.filing_date,
        publication_date=fact.publication_date,
        accession_number=fact.accession_number,
        form_type=fact.form_type,
        cik=fact.cik,
        is_ytd=is_ytd,
        is_company_extension=fact.is_company_extension,
        methodology_notes=fact.methodology_notes,
        original_value=parsed_val,
        normalized_value=final_val,
        original_unit=orig_unit,
        normalized_unit=norm_unit,
        unit_conversion_formula=unit_formula,
        original_currency=implied_ccy,
        normalized_currency=final_ccy,
        fx_rate_used=fx_used.rate if fx_used else None,
        fx_observation_date=fx_used.observation_date if fx_used else None,
        fx_source=fx_used.source if fx_used else None,
        fx_methodology=fx_used.methodology if fx_used else None,
        sign_transformation=sign_note,
        normalization_errors=errors,
        normalization_warnings=warnings,
        transformations=transformations,
    )


def normalize_market_observation(
    obs: ExtractedMarketObservation,
    *,
    target_currency: str | None = None,
    exchange_rate: ExchangeRateSpec | None = None,
) -> NormalizedFinancialObservation:
    """Normalize an OHLCV market observation preserving Decimal prices and UTC timestamps."""
    errors: list[str] = []
    transformations: list[dict[str, Any]] = []

    obs_ts = parse_datetime_utc(obs.observation_timestamp)
    if obs_ts is None:
        errors.append(f"Invalid market observation_timestamp: {obs.observation_timestamp!r}")

    parsed_prices: dict[str, Decimal | None] = {}
    for name, raw in (
        ("open_price", obs.open_raw),
        ("high_price", obs.high_raw),
        ("low_price", obs.low_raw),
        ("close_price", obs.close_raw),
    ):
        val, _, err = parse_financial_decimal(raw)
        if err or val is None:
            errors.append(f"{name}: {err}")
        parsed_prices[name] = val

    adj_close: Decimal | None = None
    if obs.adjusted_close_raw is not None:
        adj_close, _, adj_err = parse_financial_decimal(obs.adjusted_close_raw)
        if adj_err:
            errors.append(f"adjusted_close: {adj_err}")

    volume: Decimal | None = None
    if obs.volume_raw is not None:
        volume, _, vol_err = parse_financial_decimal(obs.volume_raw)
        if vol_err:
            errors.append(f"volume: {vol_err}")

    orig_ccy = obs.currency_raw.strip().upper() if obs.currency_raw else None
    norm_ccy = orig_ccy
    fx_used: ExchangeRateSpec | None = None
    if target_currency and orig_ccy and orig_ccy != target_currency and obs_ts is not None:
        for k in ("open_price", "high_price", "low_price", "close_price"):
            p_val = parsed_prices.get(k)
            if p_val is not None:
                converted, out_ccy, fx_spec, fx_err = normalize_currency_amount(
                    value=p_val,
                    original_currency=orig_ccy,
                    target_currency=target_currency,
                    exchange_rate=exchange_rate,
                    observation_date=obs_ts.date(),
                )
                if fx_err:
                    errors.append(fx_err)
                    break
                parsed_prices[k] = converted
                norm_ccy = out_ccy
                fx_used = fx_spec
        if fx_used is not None:
            transformations.append(
                {
                    "stage": "currency_normalization",
                    "from_currency": fx_used.from_currency,
                    "to_currency": fx_used.to_currency,
                    "rate": str(fx_used.rate),
                    "fx_observation_date": fx_used.observation_date.isoformat(),
                    "version": CURRENCY_NORMALIZER_VERSION,
                }
            )

    return NormalizedFinancialObservation(
        domain=ProcessingDomain.MARKET_DATA,
        entity_type="market_data",
        ticker=obs.ticker,
        exchange=obs.exchange,
        observation_timestamp=obs_ts,
        open_price=parsed_prices.get("open_price"),
        high_price=parsed_prices.get("high_price"),
        low_price=parsed_prices.get("low_price"),
        close_price=parsed_prices.get("close_price"),
        adjusted_close=adj_close,
        volume=volume,
        original_currency=orig_ccy,
        normalized_currency=norm_ccy,
        fx_rate_used=fx_used.rate if fx_used else None,
        fx_observation_date=fx_used.observation_date if fx_used else None,
        fx_source=fx_used.source if fx_used else None,
        fx_methodology=fx_used.methodology if fx_used else None,
        frequency=obs.frequency.strip().lower(),
        publication_date=obs.publication_date,
        normalization_errors=errors,
        transformations=transformations,
    )


def normalize_economic_observation(
    obs: ExtractedEconomicObservation,
) -> NormalizedFinancialObservation:
    """Normalize a macroeconomic observation preserving units, scope, and revision metadata."""
    errors: list[str] = []
    transformations: list[dict[str, Any]] = []

    parsed_val, sign_tx, parse_err = parse_financial_decimal(obs.value_raw)
    if parse_err or parsed_val is None:
        errors.append(parse_err or "Missing economic indicator value")
        parsed_val = Decimal("0")

    _, _, implied_ccy, _, _ = parse_unit_descriptor(obs.unit_raw, obs.currency_raw)
    norm_val, orig_unit, norm_unit, formula, unit_err = normalize_unit_value(
        value=parsed_val,
        unit_raw=obs.unit_raw,
        currency_raw=implied_ccy or obs.currency_raw,
    )
    if unit_err or norm_val is None:
        errors.append(unit_err or "Economic unit normalization failed")
        norm_val = parsed_val
    elif formula and formula != "identity":
        transformations.append(
            {
                "stage": "unit_normalization",
                "formula": formula,
                "original_unit": orig_unit,
                "normalized_unit": norm_unit,
                "version": UNIT_NORMALIZER_VERSION,
            }
        )

    return NormalizedFinancialObservation(
        domain=ProcessingDomain.ECONOMIC_DATA,
        entity_type="economic_indicator",
        indicator_code=obs.indicator_code,
        indicator_name=obs.indicator_name or obs.indicator_code,
        country_code=obs.country_code,
        geographic_scope=obs.geographic_scope.strip().lower(),
        observation_period=obs.observation_period,
        period_start=obs.period_start,
        period_end=obs.period_end,
        original_value=parsed_val,
        normalized_value=norm_val,
        original_unit=orig_unit,
        normalized_unit=norm_unit,
        unit_conversion_formula=formula,
        original_currency=implied_ccy,
        normalized_currency=implied_ccy,
        frequency=obs.frequency.strip().lower(),
        publication_date=obs.publication_date,
        revision_number=obs.revision_number,
        methodology_notes=obs.methodology_notes,
        sign_transformation=sign_tx,
        normalization_errors=errors,
        transformations=transformations,
    )


def normalize_extraction_batch(
    batch: ExtractionBatchResult,
    *,
    target_currency: str | None = None,
    exchange_rate: ExchangeRateSpec | None = None,
) -> list[NormalizedFinancialObservation]:
    """Normalize every extracted record in an ExtractionBatchResult."""
    normalized: list[NormalizedFinancialObservation] = []
    for fact in batch.financial_facts:
        normalized.append(
            normalize_financial_fact(
                fact,
                domain=batch.domain,
                target_currency=target_currency,
                exchange_rate=exchange_rate,
            )
        )
    for mkt in batch.market_observations:
        normalized.append(
            normalize_market_observation(
                mkt,
                target_currency=target_currency,
                exchange_rate=exchange_rate,
            )
        )
    for econ in batch.economic_observations:
        normalized.append(normalize_economic_observation(econ))
    return normalized
