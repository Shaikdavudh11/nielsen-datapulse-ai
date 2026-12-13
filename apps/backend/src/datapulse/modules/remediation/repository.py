from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from datapulse.modules.remediation.models import RemediationActionEvent, RemediationActionRecord


class RemediationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def now(self) -> datetime:
        return cast(datetime, self.session.execute(select(func.clock_timestamp())).scalar_one())

    def add(self, row: RemediationActionRecord) -> None:
        self.session.add(row)
        self.session.flush()

    def get(self, action_id: UUID, lock: bool = False) -> RemediationActionRecord:
        query = select(RemediationActionRecord).where(RemediationActionRecord.id == action_id)
        if lock:
            query = query.with_for_update()
        row = self.session.scalar(query)
        if row is None:
            raise KeyError("Unknown remediation action")
        return row

    def events(self, action_id: UUID) -> list[RemediationActionEvent]:
        return list(
            self.session.scalars(
                select(RemediationActionEvent)
                .where(RemediationActionEvent.action_id == action_id)
                .order_by(RemediationActionEvent.id)
            )
        )

    def append_event(
        self,
        action_id: UUID,
        occurred_at: datetime,
        transition: str,
        actor_id: UUID,
        details: dict[str, Any],
    ) -> None:
        self.session.add(
            RemediationActionEvent(
                action_id=action_id,
                occurred_at=occurred_at,
                transition=transition,
                actor_id=actor_id,
                details=details,
            )
        )
        self.session.flush()

    def recent(self, incident_id: UUID, limit: int) -> list[RemediationActionRecord]:
        return list(
            self.session.scalars(
                select(RemediationActionRecord)
                .where(RemediationActionRecord.incident_id == incident_id)
                .order_by(RemediationActionRecord.created_at.desc(), RemediationActionRecord.id)
                .limit(limit)
            )
        )

    def list_recent(self, limit: int) -> list[RemediationActionRecord]:
        return list(
            self.session.scalars(
                select(RemediationActionRecord)
                .order_by(RemediationActionRecord.created_at.desc(), RemediationActionRecord.id)
                .limit(limit)
            )
        )
