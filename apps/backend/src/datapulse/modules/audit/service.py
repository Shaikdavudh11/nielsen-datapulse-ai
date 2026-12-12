from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

from datapulse.modules.audit.contracts import AuditCreate, AuditEvent


class AuditStore(Protocol):
    def append(self, event: AuditEvent) -> None: ...
    def get(self, event_id: UUID) -> AuditEvent | None: ...


class AuditService:
    """Internal interface; callers own authorisation and transaction boundaries."""

    def __init__(self, store: AuditStore) -> None:
        self.store = store

    def record(self, command: AuditCreate) -> AuditEvent:
        event = AuditEvent(**command.model_dump(), id=uuid4(), occurred_at=datetime.now(UTC))
        self.store.append(event)
        return event

    def get(self, event_id: UUID) -> AuditEvent | None:
        return self.store.get(event_id)
