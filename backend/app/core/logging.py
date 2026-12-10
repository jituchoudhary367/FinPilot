"""Structured JSON logging configuration with automatic secret redaction & trace context."""

import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

from app.observability.context import current_observability_fields

_SENSITIVE_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "jwt",
        "token",
        "access_token",
        "refresh_token",
        "csrf_token",
        "api_key",
        "apikey",
        "authorization",
        "cookie",
        "set_cookie",
        "encryption_key",
        "private_key",
        "credential",
    }
)

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_SK_KEY_RE = re.compile(r"\bsk-[A-Za-z0-9\-_]{12,}\b")
_URL_PASS_RE = re.compile(r"://([^:@/\s]+):([^@/\s]+)@")


def redact_sensitive_value(value: Any, *, key_hint: str | None = None) -> Any:
    """Recursively mask credential fields and inline secret patterns in logs."""
    if key_hint is not None:
        lowered = key_hint.lower()
        if any(marker in lowered for marker in _SENSITIVE_FIELD_NAMES):
            return "[REDACTED]"

    if isinstance(value, dict):
        return {str(k): redact_sensitive_value(v, key_hint=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_sensitive_value(item) for item in value]
    if isinstance(value, str):
        masked = _BEARER_RE.sub(r"\1[REDACTED]", value)
        masked = _SK_KEY_RE.sub("sk-[REDACTED]", masked)
        masked = _URL_PASS_RE.sub(r"://\1:[REDACTED]@", masked)
        return masked
    return value


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line JSON payloads with trace context & redaction."""

    _RESERVED_ATTRS = frozenset(
        {
            "args",
            "asctime",
            "created",
            "exc_info",
            "exc_text",
            "filename",
            "funcName",
            "levelname",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "message",
            "msg",
            "name",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "thread",
            "threadName",
            "taskName",
        }
    )

    def __init__(
        self,
        *,
        service: str = "finpilot",
        environment: str = "development",
        redact: bool = True,
    ) -> None:
        super().__init__()
        self.service = service
        self.environment = environment
        self.redact = redact

    def format(self, record: logging.LogRecord) -> str:
        """Serialize a log record into a single-line redacted JSON payload."""
        raw_message = record.getMessage()
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "service": self.service,
            "environment": self.environment,
            "logger": record.name,
            "message": redact_sensitive_value(raw_message) if self.redact else raw_message,
        }

        # Inject async contextvars (trace_id, request_id, workspace_id, research_id, etc.).
        for k, v in current_observability_fields().items():
            payload.setdefault(k, v)

        for key, value in record.__dict__.items():
            if key not in self._RESERVED_ATTRS and not key.startswith("_"):
                payload[key] = redact_sensitive_value(value, key_hint=key) if self.redact else value

        if record.exc_info:
            exc_text = self.formatException(record.exc_info)
            payload["exception"] = redact_sensitive_value(exc_text) if self.redact else exc_text

        return json.dumps(payload, default=str)


def configure_logging(
    log_level: str = "INFO",
    *,
    service: str = "finpilot",
    environment: str = "development",
    redact: bool = True,
) -> None:
    """Configure root and framework loggers with structured JSON output."""
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter(service=service, environment=environment, redact=redact))

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(numeric_level)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        framework_logger = logging.getLogger(logger_name)
        framework_logger.handlers.clear()
        framework_logger.propagate = True
        framework_logger.setLevel(numeric_level)

    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
