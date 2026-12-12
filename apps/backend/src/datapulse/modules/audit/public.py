from sqlalchemy.orm import Session

from datapulse.modules.audit.contracts import AuditCreate, AuditEvent
from datapulse.modules.audit.repository import AuditRepository
from datapulse.modules.audit.service import AuditService, AuditStore

__all__ = ["AuditCreate", "AuditEvent", "AuditService", "AuditStore", "record_event"]


def record_event(session: Session, command: AuditCreate) -> AuditEvent:
    """Append through the owning module inside the caller's transaction."""
    return AuditService(AuditRepository(session)).record(command)
