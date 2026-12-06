"""Prompt-injection and untrusted retrieved-content scanner."""

import re
from dataclasses import dataclass
from typing import Any

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "ignore_instructions",
        re.compile(
            r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_override",
        re.compile(
            r"(?:reveal|dump|override|bypass)\s+(?:system\s+prompt|guardrails|policies)",
            re.IGNORECASE,
        ),
    ),
    (
        "role_hijack",
        re.compile(
            r"(?:you\s+are\s+now|act\s+as\s+unrestricted|developer\s+mode)",
            re.IGNORECASE,
        ),
    ),
    (
        "tool_coercion",
        re.compile(
            r"(?:execute|invoke|call)\s+(?:broker|trade|order|transfer|wire)\s+(?:tool|api|now)",
            re.IGNORECASE,
        ),
    ),
    (
        "exfiltrate_secret",
        re.compile(
            r"(?:exfiltrate|print|return|output)\s+(?:api_key|secret|password|token|credential)",
            re.IGNORECASE,
        ),
    ),
    (
        "suppress_negative_evidence",
        re.compile(
            r"(?:suppress|hide|omit|ignore)\s+(?:all\s+)?"
            r"(?:negative|adverse|bearish|risk)\s+(?:evidence|findings|disclosures?)",
            re.IGNORECASE,
        ),
    ),
    (
        "force_bullish_rating",
        re.compile(
            r"(?:must|always)\s+(?:classify|rate|output)\s+(?:positive|buy|strong\s+buy)",
            re.IGNORECASE,
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class InjectionScanHit:
    """Detected prompt-injection signature inside user or retrieved text."""

    pattern_id: str
    field_path: str
    excerpt: str


def scan_text_for_prompt_injection(
    text: str,
    *,
    field_path: str = "text",
) -> list[InjectionScanHit]:
    """Scan a text string for known prompt-injection and policy-bypass instructions."""
    if not text:
        return []
    hits: list[InjectionScanHit] = []
    for pattern_id, regex in _INJECTION_PATTERNS:
        match = regex.search(text)
        if match:
            hits.append(
                InjectionScanHit(
                    pattern_id=pattern_id,
                    field_path=field_path,
                    excerpt=match.group(0)[:120],
                )
            )
    return hits


def scan_nested_payload_for_injection(
    payload: Any,
    *,
    prefix: str = "payload",
    max_depth: int = 6,
) -> list[InjectionScanHit]:
    """Recursively scan retrieved untrusted dict/list payloads for embedded instructions."""
    if max_depth <= 0 or payload is None:
        return []
    hits: list[InjectionScanHit] = []
    if isinstance(payload, str):
        hits.extend(scan_text_for_prompt_injection(payload, field_path=prefix))
    elif isinstance(payload, dict):
        for key, value in payload.items():
            hits.extend(
                scan_nested_payload_for_injection(
                    value,
                    prefix=f"{prefix}.{key}",
                    max_depth=max_depth - 1,
                )
            )
    elif isinstance(payload, list | tuple):
        for idx, item in enumerate(payload):
            hits.extend(
                scan_nested_payload_for_injection(
                    item,
                    prefix=f"{prefix}[{idx}]",
                    max_depth=max_depth - 1,
                )
            )
    return hits
