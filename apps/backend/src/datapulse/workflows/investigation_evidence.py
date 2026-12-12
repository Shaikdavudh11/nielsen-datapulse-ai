"""Scope tools once from the requested incident; model arguments cannot widen it."""

from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.investigation.contracts import Capability, Evidence, EvidenceData
from datapulse.modules.telemetry.public import (
    DatasetReader,
    RuleResult,
    collect_snapshot,
    job_evidence,
)


class WorkloadReader(Protocol):
    def read(self) -> Evidence: ...


class ApplicationEvidenceSource:
    def __init__(
        self,
        database: Database,
        settings: Settings,
        incident_id: UUID,
        workloads: WorkloadReader,
        objects: DatasetReader | None = None,
    ) -> None:
        self.database, self.settings, self.workloads = database, settings, workloads
        self.objects = objects
        with database.transaction() as session:
            service = IncidentService(session)
            self.incident = service.get(incident_id)
            history = service.history(incident_id, 1)
        if not history:
            raise ValueError("Incident lacks evaluation evidence")
        self.baseline = Evidence.create(
            source="incident",
            observed_at=datetime.fromisoformat(history[0]["observed_at"]),
            collected_at=datetime.now(UTC),
            status="historical",
            reason="collected",
            data=EvidenceData(result=RuleResult.model_validate(history[0]["result"])),
        )

    def get(self, capability: Capability) -> Evidence:
        now = datetime.now(UTC)
        if capability == "kubernetes":
            return self.workloads.read()
        if capability == "etl":
            if not self.incident.job_id:
                return Evidence.create(
                    source=capability,
                    observed_at=None,
                    collected_at=now,
                    status="unavailable",
                    reason="no_job",
                    data=EvidenceData(),
                )
            job = job_evidence(self.database, self.incident.job_id)
            now = datetime.now(UTC)
            return Evidence.create(
                source=capability,
                observed_at=now,
                collected_at=now,
                status="available",
                reason="collected",
                data=EvidenceData(job=job),
            )
        snapshot = collect_snapshot(
            self.database,
            self.incident.group,
            self.settings.reliability,
            self.incident.job_id,
            self.objects,
        )
        stale = capability == "kafka" and (
            not snapshot.consumer_running
            or snapshot.heartbeat_at is None
            or not 0
            <= (snapshot.observed_at - snapshot.heartbeat_at).total_seconds()
            < self.settings.reliability.heartbeat_max_seconds
            or snapshot.lag is None
        )
        return Evidence.create(
            source=capability,
            observed_at=snapshot.heartbeat_at if capability == "kafka" else snapshot.observed_at,
            collected_at=datetime.now(UTC),
            status="stale" if stale else "available",
            reason="stale" if stale else "collected",
            data=EvidenceData(snapshot=snapshot),
        )
