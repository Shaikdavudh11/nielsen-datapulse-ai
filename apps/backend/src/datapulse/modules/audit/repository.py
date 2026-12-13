from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from datapulse.modules.audit.contracts import AuditEvent
from datapulse.modules.audit.models import AuditLog


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def append(self, event: AuditEvent) -> None:
        self.session.add(AuditLog(**event.model_dump()))
        self.session.flush()

    def get(self, event_id: UUID) -> AuditEvent | None:
        row = self.session.get(AuditLog, event_id)
        if row is None:
            return None
        return AuditEvent(**{field: getattr(row, field) for field in AuditEvent.model_fields})

    def list_recent(self, limit: int = 50) -> list[AuditEvent]:
        rows = self.session.scalars(
            select(AuditLog).order_by(AuditLog.occurred_at.desc(), AuditLog.id).limit(limit)
        )
        return [
            AuditEvent(**{field: getattr(row, field) for field in AuditEvent.model_fields})
            for row in rows
        ]
