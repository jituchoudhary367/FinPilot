"""Sensitive output and credential leak scanner built on Phase 6 scrubbers."""

import re
from dataclasses import dataclass

_SECRET_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "api_key_or_token",
        re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"),
    ),
    (
        "bearer_header",
        re.compile(r"Bearer\s+[A-Za-z0-9\-_\.=]{16,}", re.IGNORECASE),
    ),
    (
        "postgres_dsn",
        re.compile(r"postgresql(?:\+asyncpg)?://[^\s\"']+:[^\s\"']+@[^\s\"']+"),
    ),
)


@dataclass(frozen=True, slots=True)
class SensitiveLeakHit:
    """Detected credential or internal secret leak inside generated output."""

    leak_type: str
    field_name: str


def scan_text_for_sensitive_leaks(text: str, *, field_name: str = "text") -> list[SensitiveLeakHit]:
    """Inspect serialized text for leaked secrets or connection strings."""
    if not text:
        return []
    hits: list[SensitiveLeakHit] = []
    for leak_type, regex in _SECRET_LEAK_PATTERNS:
        if regex.search(text):
            hits.append(SensitiveLeakHit(leak_type=leak_type, field_name=field_name))
    return hits
