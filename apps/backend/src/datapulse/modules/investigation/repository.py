from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from datapulse.modules.investigation.models import Investigation


class InvestigationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def now(self) -> datetime:
        return cast(datetime, self.session.execute(select(func.clock_timestamp())).scalar_one())

    def add(self, values: dict[str, Any]) -> None:
        inserted = self.session.scalar(
            insert(Investigation)
            .values(**values)
            .on_conflict_do_nothing()
            .returning(Investigation.id)
        )
        if inserted is None:
            raise ValueError("Investigation ID already exists; inspect or start a new attempt")

    def get(self, investigation_id: UUID, lock: bool = False) -> Investigation:
        query = select(Investigation).where(Investigation.id == investigation_id)
        if lock:
            query = query.with_for_update()
        row = self.session.scalar(query)
        if row is None:
            raise KeyError("Unknown investigation")
        return row

    def recent(self, incident_id: UUID | None, limit: int) -> list[Investigation]:
        query = (
            select(Investigation)
            .order_by(Investigation.created_at.desc(), Investigation.id)
            .limit(limit)
        )
        if incident_id:
            query = query.where(Investigation.incident_id == incident_id)
        return list(self.session.scalars(query))
