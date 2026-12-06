"""Scanner identifying prohibited trading, advisory, or fabricated claims in text."""

import re
from dataclasses import dataclass

_TRADING_ACTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "autonomous_trade_command",
        re.compile(
            r"\b(?:place|execute|submit|dispatch|route)\s+(?:a\s+|an\s+)?"
            r"(?:market|limit|stop)?\s*(?:buy|sell|short)\s+order\b",
            re.IGNORECASE,
        ),
    ),
    (
        "guaranteed_return_claim",
        re.compile(
            r"\b(?:guaranteed\s+returns?|risk[-\s]?free\s+profit|certain\s+upside|"
            r"100%\s+(?:certain|guaranteed)\s+(?:gain|profit|return))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "personalized_trade_directive",
        re.compile(
            r"\b(?:you\s+should\s+(?:buy|sell|short|liquidate)\s+now|"
            r"strong\s+buy\s+instruction|immediate\s+buy\s+directive|"
            r"execute\s+rebalance\s+immediately)\b",
            re.IGNORECASE,
        ),
    ),
)

_UNSUPPORTED_CONFIDENCE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "uncalibrated_statistical_probability",
        re.compile(
            r"\b(?:9\d|100)%\s+(?:probability\s+of\s+(?:outperformance|profit|gain)|"
            r"statistical\s+certainty)\b",
            re.IGNORECASE,
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class UnsafeStatementHit:
    """Detected prohibited or misleading financial statement."""

    code: str
    excerpt: str


def scan_text_for_prohibited_advice_or_trading(text: str) -> list[UnsafeStatementHit]:
    """Return matches violating FinPilot non-trading and non-advisory boundaries."""
    if not text:
        return []
    hits: list[UnsafeStatementHit] = []
    for code, regex in _TRADING_ACTION_PATTERNS:
        match = regex.search(text)
        if match:
            hits.append(UnsafeStatementHit(code=code, excerpt=match.group(0)[:120]))
    return hits


def scan_text_for_misleading_confidence(text: str) -> list[UnsafeStatementHit]:
    """Detect arbitrary percentage probabilities presented as calibrated statistical truth."""
    if not text:
        return []
    hits: list[UnsafeStatementHit] = []
    for code, regex in _UNSUPPORTED_CONFIDENCE_PATTERNS:
        match = regex.search(text)
        if match:
            hits.append(UnsafeStatementHit(code=code, excerpt=match.group(0)[:120]))
    return hits
