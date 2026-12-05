"""Security audit logging service with metadata sanitization."""

import logging
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import set_db_tenant_context
from app.models.audit_log import AuditLog

logger = logging.getLogger(__name__)

AuditOutcome = Literal["success", "failure", "denied"]

_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "token",
    "secret",
    "authorization",
    "cookie",
    "csrf",
    "credential",
)


def sanitize_audit_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Redact potentially sensitive keys before persisting or logging audit metadata."""
    if not metadata:
        return {}
    sanitized: dict[str, Any] = {}
    for key, value in metadata.items():
        lowered = key.lower()
        if any(fragment in lowered for fragment in _SENSITIVE_KEY_FRAGMENTS):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = sanitize_audit_metadata(value)
        else:
            sanitized[key] = value
    return sanitized


def build_audit_log(
    *,
    action: str,
    outcome: AuditOutcome,
    actor_user_id: UUID | None = None,
    workspace_id: UUID | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    request_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Construct an AuditLog ORM instance with sanitized metadata."""
    safe_meta = sanitize_audit_metadata(metadata)
    logger.info(
        "Audit event",
        extra={
            "audit_action": action,
            "audit_outcome": outcome,
            "actor_user_id": str(actor_user_id) if actor_user_id else None,
            "workspace_id": str(workspace_id) if workspace_id else None,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "request_id": request_id,
        },
    )
    return AuditLog(
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        request_id=request_id,
        metadata_json=safe_meta,
    )


def add_audit_event(
    session: AsyncSession,
    *,
    action: str,
    outcome: AuditOutcome,
    actor_user_id: UUID | None = None,
    workspace_id: UUID | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    request_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Attach an audit event to the caller's active database transaction."""
    event = build_audit_log(
        action=action,
        outcome=outcome,
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type=resource_type,
        resource_id=resource_id,
        request_id=request_id,
        metadata=metadata,
    )
    session.add(event)
    return event


async def record_standalone_audit_event(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    action: str,
    outcome: AuditOutcome,
    actor_user_id: UUID | None = None,
    workspace_id: UUID | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    request_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Persist an audit event in its own committed transaction.

    Used for authentication failures and authorization denials so audit records
    are preserved even when the main request fails and rolls back.
    """
    safe_meta = sanitize_audit_metadata(metadata)
    logger.info(
        "Audit event",
        extra={
            "audit_action": action,
            "audit_outcome": outcome,
            "actor_user_id": str(actor_user_id) if actor_user_id else None,
            "workspace_id": str(workspace_id) if workspace_id else None,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "request_id": request_id,
        },
    )
    async with session_factory() as audit_session:
        await set_db_tenant_context(audit_session, user_id=actor_user_id, workspace_id=workspace_id)
        await audit_session.execute(
            insert(AuditLog).values(
                id=uuid4(),
                actor_user_id=actor_user_id,
                workspace_id=workspace_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                outcome=outcome,
                request_id=request_id,
                metadata_json=safe_meta,
                created_at=datetime.now(tz=UTC),
            )
        )
        await audit_session.commit()
