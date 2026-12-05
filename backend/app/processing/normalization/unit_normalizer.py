"""Deterministic unit normalization using exact Decimal arithmetic."""

from decimal import Decimal

from app.processing.parsers.unit_parser import parse_unit_descriptor

UNIT_NORMALIZER_VERSION = "2026.12.v1"

_SCALABLE_UNITS = frozenset({"thousands", "millions", "billions"})


def normalize_unit_value(
    *,
    value: Decimal,
    unit_raw: str | None,
    currency_raw: str | None,
) -> tuple[Decimal | None, str | None, str | None, str | None, str | None]:
    """Scale numeric value deterministically to canonical base units.

    Returns (normalized_value, original_unit, normalized_unit, formula, error_message).
    """
    parsed_unit, mult, resolved_ccy, hint, parse_err = parse_unit_descriptor(unit_raw, currency_raw)
    if parse_err or parsed_unit is None:
        return None, unit_raw, None, None, parse_err

    if parsed_unit in _SCALABLE_UNITS:
        normalized_value = value * mult
        target_unit = "currency" if resolved_ccy else "units"
        formula = hint or f"{parsed_unit}->{target_unit} (*{mult})"
        return normalized_value, parsed_unit, target_unit, formula, None

    # Non-scalable units (currency, percent, ratio, shares, basis_points, index_points, units)
    return value, parsed_unit, parsed_unit, hint or "identity", None
