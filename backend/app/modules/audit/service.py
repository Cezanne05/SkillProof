"""Append-only audit log writer with secret key sanitization."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog

_SENSITIVE_KEY_PARTS = ("password", "token", "secret", "hash", "cookie", "key", "document_bytes")


def _sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not metadata:
        return {}
    clean: dict[str, Any] = {}
    for key, value in metadata.items():
        lowered = key.lower()
        if any(part in lowered for part in _SENSITIVE_KEY_PARTS):
            clean[key] = "[REDACTED]"
        else:
            clean[key] = value
    return clean


def record_audit_event(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_role_snapshot: str | None = None,
    metadata: dict[str, Any] | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role_snapshot=actor_role_snapshot,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        metadata_json=_sanitize_metadata(metadata),
        request_id=request_id,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
