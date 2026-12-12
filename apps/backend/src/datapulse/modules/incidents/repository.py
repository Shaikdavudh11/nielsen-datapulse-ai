"""Caller owns the transaction; per-fingerprint locks serialize condition changes."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from datapulse.modules.incidents.models import Incident, IncidentEvent


class IncidentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, incident_id: UUID) -> Incident | None:
        return self.session.get(Incident, incident_id)

    def lock(self, fingerprint: str) -> None:
        key = int.from_bytes(bytes.fromhex(fingerprint)[:8], signed=True)
        self.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})

    def latest(self, fingerprint: str) -> datetime | None:
        return self.session.scalar(
            select(func.max(IncidentEvent.observed_at)).where(
                IncidentEvent.fingerprint == fingerprint
            )
        )

    def active(self, fingerprint: str) -> Incident | None:
        return self.session.scalar(
            select(Incident).where(Incident.fingerprint == fingerprint, Incident.status == "open")
        )

    def add(self, row: Incident | IncidentEvent) -> None:
        self.session.add(row)
        self.session.flush()

    def list_incidents(self, limit: int, status: str | None) -> list[Incident]:
        query = select(Incident).order_by(Incident.opened_at.desc(), Incident.id).limit(limit)
        if status:
            query = query.where(Incident.status == status)
        return list(self.session.scalars(query))

    def history(self, incident_id: UUID, limit: int) -> list[dict[str, Any]]:
        rows = self.session.scalars(
            select(IncidentEvent)
            .where(IncidentEvent.incident_id == incident_id)
            .order_by(IncidentEvent.observed_at.desc())
            .limit(limit)
        )
        return [
            dict(
                id=str(row.id),
                observed_at=row.observed_at.isoformat(),
                transition=row.transition,
                result=row.result,
                policy=row.policy,
                evidence=row.evidence,
            )
            for row in rows
        ]

    def related(
        self, group: str, job_id: UUID | None, start: datetime, end: datetime
    ) -> list[IncidentEvent]:
        return list(
            self.session.scalars(
                select(IncidentEvent)
                .join(Incident, Incident.id == IncidentEvent.incident_id)
                .where(
                    Incident.group == group,
                    (Incident.job_id.is_(None) | (Incident.job_id == job_id)),
                    IncidentEvent.observed_at >= start,
                    IncidentEvent.observed_at <= end,
                )
                .order_by(IncidentEvent.observed_at, IncidentEvent.id)
                .limit(41)
            )
        )
