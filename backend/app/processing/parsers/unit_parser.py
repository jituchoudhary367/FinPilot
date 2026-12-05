"""Structural financial unit and scale parser."""

from decimal import Decimal

# Maps parsed unit alias -> (canonical_unit, multiplier_to_base, implied_currency, scale_note)
_UNIT_ALIASES: dict[str, tuple[str, Decimal, str | None, str | None]] = {
    "usd": ("currency", Decimal("1"), "USD", None),
    "eur": ("currency", Decimal("1"), "EUR", None),
    "gbp": ("currency", Decimal("1"), "GBP", None),
    "inr": ("currency", Decimal("1"), "INR", None),
    "jpy": ("currency", Decimal("1"), "JPY", None),
    "chf": ("currency", Decimal("1"), "CHF", None),
    "cad": ("currency", Decimal("1"), "CAD", None),
    "aud": ("currency", Decimal("1"), "AUD", None),
    "hkd": ("currency", Decimal("1"), "HKD", None),
    "sgd": ("currency", Decimal("1"), "SGD", None),
    "cny": ("currency", Decimal("1"), "CNY", None),
    "currency": ("currency", Decimal("1"), None, None),
    "units": ("units", Decimal("1"), None, None),
    "unit": ("units", Decimal("1"), None, None),
    "thousands": ("thousands", Decimal("1000"), None, "thousands->units (*1000)"),
    "usd_thousands": ("thousands", Decimal("1000"), "USD", "thousands->currency (*1000)"),
    "millions": ("millions", Decimal("1000000"), None, "millions->units (*1000000)"),
    "usd_millions": ("millions", Decimal("1000000"), "USD", "millions->currency (*1000000)"),
    "eur_millions": ("millions", Decimal("1000000"), "EUR", "millions->currency (*1000000)"),
    "inr_millions": ("millions", Decimal("1000000"), "INR", "millions->currency (*1000000)"),
    "billions": ("billions", Decimal("1000000000"), None, "billions->units (*1000000000)"),
    "usd_billions": (
        "billions",
        Decimal("1000000000"),
        "USD",
        "billions->currency (*1000000000)",
    ),
    "percent": ("percent", Decimal("1"), None, None),
    "percentage": ("percent", Decimal("1"), None, None),
    "%": ("percent", Decimal("1"), None, None),
    "ratio": ("ratio", Decimal("1"), None, None),
    "multiple": ("ratio", Decimal("1"), None, None),
    "bps": ("basis_points", Decimal("1"), None, None),
    "basis_points": ("basis_points", Decimal("1"), None, None),
    "shares": ("shares", Decimal("1"), None, None),
    "usd/shares": ("currency", Decimal("1"), "USD", "per_share"),
    "per_share": ("currency", Decimal("1"), None, "per_share"),
    "index_points": ("index_points", Decimal("1"), None, None),
    "index": ("index_points", Decimal("1"), None, None),
}


def parse_unit_descriptor(
    unit_raw: str | None, currency_raw: str | None
) -> tuple[str | None, Decimal, str | None, str | None, str | None]:
    """Parse raw unit and currency tokens safely.

    Returns (unit_code, scale_multiplier, resolved_currency, formula_hint, error_message).
    """
    currency = currency_raw.strip().upper() if currency_raw and currency_raw.strip() else None
    if not unit_raw or not str(unit_raw).strip():
        if currency:
            return "currency", Decimal("1"), currency, "exact", None
        return None, Decimal("1"), None, None, "Unit is missing"

    token = str(unit_raw).strip().lower().replace(" ", "_").replace("-", "_")
    entry = _UNIT_ALIASES.get(token)
    if entry is not None:
        unit_code, mult, implied_ccy, hint = entry
        final_ccy = currency or implied_ccy
        return unit_code, mult, final_ccy, hint, None

    # Support "<CCY>_thousands" / "<CCY>_millions" / "<CCY>_billions" dynamically
    for suffix, mult, scale_name in (
        ("_thousands", Decimal("1000"), "thousands"),
        ("_millions", Decimal("1000000"), "millions"),
        ("_billions", Decimal("1000000000"), "billions"),
    ):
        if token.endswith(suffix) and len(token) == 3 + len(suffix):
            ccy_prefix = token[:3].upper()
            return (
                scale_name,
                mult,
                currency or ccy_prefix,
                f"{scale_name}->currency (*{mult})",
                None,
            )

    return None, Decimal("1"), currency, None, f"Unsupported or unrecognized unit: {unit_raw!r}"
