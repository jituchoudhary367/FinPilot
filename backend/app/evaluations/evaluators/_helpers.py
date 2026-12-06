"""Shared helper utilities for deterministic benchmark evaluators."""

from decimal import Decimal, InvalidOperation
from typing import Any


def lookup_nested_value(container: Any, dotted_path: str) -> Any:
    """Resolve dot-separated path (and simple metric list matching) inside structured dicts."""
    if not dotted_path:
        return None
    parts = dotted_path.split(".")
    cur: Any = container
    for part in parts:
        if isinstance(cur, dict):
            if part in cur:
                cur = cur[part]
                continue
            return None
        if isinstance(cur, list):
            # Support lookup by metric_name or index inside list of dicts.
            if part.isdigit():
                idx = int(part)
                cur = cur[idx] if 0 <= idx < len(cur) else None
                continue
            matched = next(
                (
                    item
                    for item in cur
                    if isinstance(item, dict)
                    and (
                        item.get("metric_name") == part
                        or item.get("risk_category") == part
                        or item.get("indicator_code") == part
                    )
                ),
                None,
            )
            if matched is not None:
                cur = matched
                continue
            return None
        return None
    return cur


def to_decimal(raw: Any) -> Decimal | None:
    """Safely convert serialized numeric value to Decimal."""
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return Decimal(str(raw).replace("%", "").strip())
    except InvalidOperation:
        return None
