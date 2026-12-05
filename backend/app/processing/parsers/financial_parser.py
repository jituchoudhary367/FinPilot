"""Deterministic numeric and accounting-convention parsers."""

from decimal import Decimal, InvalidOperation
from typing import Any


def parse_financial_decimal(value: Any) -> tuple[Decimal | None, str | None, str | None]:
    """Parse raw numeric input safely into Decimal, tracking sign conventions.

    Returns (parsed_decimal, sign_transformation, error_message).
    """
    if value is None:
        return None, None, "Value is missing"
    if isinstance(value, bool):
        return None, None, "Boolean values are not valid numeric financial values"
    if isinstance(value, Decimal):
        if not value.is_finite():
            return None, None, "Non-finite Decimal value"
        return value, None, None
    if isinstance(value, int):
        return Decimal(value), None, None
    if isinstance(value, float):
        try:
            dec = Decimal(str(value))
            if not dec.is_finite():
                return None, None, "Non-finite float value"
            return dec, None, None
        except InvalidOperation:
            return None, None, f"Invalid float value: {value!r}"

    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None, None, "Numeric string is blank"
        sign_transform: str | None = None
        if raw.startswith("(") and raw.endswith(")"):
            raw = f"-{raw[1:-1].strip()}"
            sign_transform = "parentheses_negative"
        raw = raw.replace(",", "").replace(" ", "")
        for sym in ("$", "€", "£", "₹", "¥"):
            raw = raw.replace(sym, "")
        try:
            dec = Decimal(raw)
            if not dec.is_finite():
                return None, None, f"Non-finite value: {value!r}"
            return dec, sign_transform, None
        except InvalidOperation:
            return None, None, f"Unable to parse financial number from {value!r}"

    return None, None, f"Unsupported numeric type: {type(value).__name__}"
