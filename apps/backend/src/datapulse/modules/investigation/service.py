"""Investigation lifecycle persistence; external work is never inside a transaction."""

from hashlib import sha256
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.modules.audit.public import AuditCreate, record_event
from datapulse.modules.investigation.contracts import (
    Capability,
    InvestigationReport,
    InvestigationRun,
)
from datapulse.modules.investigation.repository import InvestigationRepository

INVESTIGATOR_ACTOR = uuid5(NAMESPACE_URL, "datapulse:local-system:dataops-investigator")


class InvestigationService:
    def __init__(self, database: Database) -> None:
        self.database = database

    def start(
        self,
        investigation_id: UUID,
        incident_id: UUID,
        question: str,
        intent: list[Capability],
        settings: Settings,
    ) -> None:
        if not question.strip() or len(question) > 1000:
            raise ValueError("Question length is invalid")
        with self.database.transaction() as session:
            repo = InvestigationRepository(session)
            repo.add(
                dict(
                    id=investigation_id,
                    incident_id=incident_id,
                    state="running",
                    question_sha256=sha256(question.encode()).hexdigest(),
                    intent=intent,
                    provider=settings.investigation.provider,
                    created_at=repo.now(),
                    configuration=dict(
                        investigation=settings.investigation.model_dump(mode="json"),
                        reliability=settings.reliability.model_dump(mode="json"),
                        root_cause=settings.root_cause.model_dump(mode="json"),
                    ),
                )
            )
            record_event(
                session,
                AuditCreate(
                    actor_id=INVESTIGATOR_ACTOR,
                    action="investigation.started",
                    resource_type="investigation",
                    resource_id=investigation_id,
                    request_id=investigation_id,
                ),
            )

    def finish(self, report: InvestigationReport) -> None:
        if len(report.model_dump_json().encode()) > 131072:
            raise ValueError("Investigation report exceeds storage budget")
        with self.database.transaction() as session:
            repo = InvestigationRepository(session)
            row = repo.get(report.investigation_id, lock=True)
            if (
                row.state != "running"
                or row.incident_id != report.incident_id
                or row.intent != report.intent
            ):
                raise ValueError("Investigation is finalized or has a different scope")
            row.state, row.report, row.finished_at = (
                report.state,
                report.model_dump(mode="json"),
                repo.now(),
            )
            session.flush()
            record_event(
                session,
                AuditCreate(
                    actor_id=INVESTIGATOR_ACTOR,
                    action=f"investigation.{report.state}",
                    resource_type="investigation",
                    resource_id=row.id,
                    request_id=row.id,
                ),
            )

    def get(self, investigation_id: UUID) -> InvestigationRun:
        with self.database.transaction() as session:
            return InvestigationRun.model_validate(
                InvestigationRepository(session).get(investigation_id)
            )

    def recent(self, incident_id: UUID | None = None, limit: int = 20) -> list[dict[str, Any]]:
        if not 1 <= limit <= 50:
            raise ValueError("History limit must be between 1 and 50")
        with self.database.transaction() as session:
            return [
                InvestigationRun.model_validate(row).model_dump(
                    mode="json", exclude={"report", "configuration"}
                )
                for row in InvestigationRepository(session).recent(incident_id, limit)
            ]
