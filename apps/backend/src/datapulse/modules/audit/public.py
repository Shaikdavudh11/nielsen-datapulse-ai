from sqlalchemy.orm import Session

from datapulse.modules.audit.contracts import AuditCreate, AuditEvent
from datapulse.modules.audit.repository import AuditRepository
from datapulse.modules.audit.service import AuditService, AuditStore

__all__ = [
    "AuditCreate",
    "AuditEvent",
    "AuditService",
    "AuditStore",
    "list_recent_events",
    "record_event",
]


def record_event(session: Session, command: AuditCreate) -> AuditEvent:
    """Append through the owning module inside the caller's transaction."""
    return AuditService(AuditRepository(session)).record(command)


def list_recent_events(session: Session, limit: int = 50) -> list[AuditEvent]:
    """Read recent immutable audit records inside the caller's transaction."""
    if not 1 <= limit <= 100:
        raise ValueError("Audit limit must be between 1 and 100")
    return AuditRepository(session).list_recent(limit)
