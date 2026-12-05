"""Deterministic currency normalization requiring explicit FX sources and dates."""

from datetime import date
from decimal import Decimal

from app.schemas.processing import ExchangeRateSpec

CURRENCY_NORMALIZER_VERSION = "2026.12.v1"


def normalize_currency_amount(
    *,
    value: Decimal,
    original_currency: str | None,
    target_currency: str | None,
    exchange_rate: ExchangeRateSpec | None,
    observation_date: date | None,
) -> tuple[Decimal | None, str | None, ExchangeRateSpec | None, str | None]:
    """Convert monetary values only when explicit historical FX policy & rate are supplied.

    Returns (converted_value, effective_currency, fx_spec_used, error_message).
    """
    orig_ccy = original_currency.strip().upper() if original_currency else None
    tgt_ccy = target_currency.strip().upper() if target_currency else None

    if tgt_ccy is None or orig_ccy is None or orig_ccy == tgt_ccy:
        return value, orig_ccy, None, None

    if exchange_rate is None:
        return (
            None,
            orig_ccy,
            None,
            f"Currency conversion from {orig_ccy} to {tgt_ccy} requested without ExchangeRateSpec",
        )

    fx_from = exchange_rate.from_currency.strip().upper()
    fx_to = exchange_rate.to_currency.strip().upper()
    if fx_from != orig_ccy or fx_to != tgt_ccy:
        return (
            None,
            orig_ccy,
            None,
            f"ExchangeRateSpec ({fx_from}->{fx_to}) mismatches requested ({orig_ccy}->{tgt_ccy})",
        )

    # Prevent blindly applying today's FX to historical financial periods without explicit policy.
    if (
        observation_date is not None
        and abs((exchange_rate.observation_date - observation_date).days) > 14
        and exchange_rate.methodology != "explicit_historical_override"
    ):
        return (
            None,
            orig_ccy,
            None,
            f"FX observation date ({exchange_rate.observation_date}) diverges from period end "
            f"({observation_date}); supply matching historical rate or override methodology",
        )

    converted = value * exchange_rate.rate
    return converted, tgt_ccy, exchange_rate, None
