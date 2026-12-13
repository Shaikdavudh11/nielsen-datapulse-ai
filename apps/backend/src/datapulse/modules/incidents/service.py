"""Only trusted internal observations enter here; no unauthenticated mutation route."""

import json
from datetime import datetime
from hashlib import sha256
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy.orm import Session

from datapulse.core.reliability_config import ReliabilityPolicy, RuleName
from datapulse.modules.audit.public import AuditCreate, record_event
from datapulse.modules.incidents.contracts import (
    Decision,
    EvaluationReport,
    IncidentView,
    RelatedEvaluation,
    RelatedHistory,
    Transition,
)
from datapulse.modules.incidents.models import Incident, IncidentEvent
from datapulse.modules.incidents.repository import IncidentRepository
from datapulse.modules.telemetry.public import ReliabilitySnapshot, RuleResult, evaluate

DETECTOR_ACTOR = uuid5(NAMESPACE_URL, "datapulse:local-system:reliability-detector")

JOB_RULES = {"etl_failure", "missing_records", "dataset_completeness"}


def fingerprint(snapshot: ReliabilitySnapshot, rule: RuleName) -> str:
    scope = [
        "synthetic-audience-v1",
        snapshot.group,
        rule,
        str(snapshot.job_id) if rule in JOB_RULES and snapshot.job_id else None,
    ]
    return sha256(json.dumps(scope, separators=(",", ":")).encode()).hexdigest()


def transition(active: bool, result: RuleResult) -> Transition:
    if result.status == "breached":
        return "correlated" if active else "opened"
    if result.status == "healthy" and active:
        return "cleared"
    return "unchanged"


class IncidentService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = IncidentRepository(session)

    def evaluate(
        self, snapshot: ReliabilitySnapshot, policy: ReliabilityPolicy
    ) -> EvaluationReport:
        repo, decisions = self.repository, []
        request_id = uuid4()
        # Stable ordering prevents deadlocks across overlapping eight-rule evaluations.
        results = sorted(
            evaluate(snapshot, policy), key=lambda result: fingerprint(snapshot, result.rule)
        )
        for result in results:
            key = fingerprint(snapshot, result.rule)
            repo.lock(key)
            latest, active = repo.latest(key), repo.active(key)
            if latest is not None and snapshot.observed_at <= latest:
                decisions.append(
                    Decision(
                        result=result,
                        transition="ignored",
                        incident_id=active.id if active else None,
                    )
                )
                continue
            change = transition(active is not None, result)
            if change == "opened":
                active = Incident(
                    id=uuid4(),
                    fingerprint=key,
                    rule=result.rule,
                    group=snapshot.group,
                    job_id=snapshot.job_id if result.rule in JOB_RULES else None,
                    severity=result.severity,
                    status="open",
                    opened_at=snapshot.observed_at,
                    last_seen_at=snapshot.observed_at,
                )
                repo.add(active)
            elif change == "correlated" and active:
                active.last_seen_at = snapshot.observed_at
            # Cleared measurements do not bypass FR-13 recovery verification.
            repo.add(
                IncidentEvent(
                    id=uuid4(),
                    incident_id=active.id if active else None,
                    fingerprint=key,
                    observed_at=snapshot.observed_at,
                    transition=change,
                    result=result.model_dump(mode="json"),
                    policy=policy.model_dump(mode="json"),
                    evidence=snapshot.model_dump(mode="json"),
                )
            )
            if active and change in {"opened", "correlated", "cleared"}:
                record_event(
                    self.session,
                    AuditCreate(
                        actor_id=DETECTOR_ACTOR,
                        action=f"reliability.incident_{change}",
                        resource_type="incident",
                        resource_id=active.id,
                        request_id=request_id,
                    ),
                )
            decisions.append(
                Decision(
                    result=result, transition=change, incident_id=active.id if active else None
                )
            )
        return EvaluationReport(observed_at=snapshot.observed_at, decisions=decisions)

    def get(self, incident_id: UUID) -> IncidentView:
        row = self.repository.get(incident_id)
        if row is None:
            raise KeyError("Unknown incident")
        return IncidentView.model_validate(row)

    def resolve(
        self, incident_id: UUID, actor_id: UUID, resolved_at: datetime, reason: str
    ) -> IncidentView:
        row = self.repository.get(incident_id)
        if row is None:
            raise KeyError("Unknown incident")
        if row.status == "resolved":
            return IncidentView.model_validate(row)
        row.status = "resolved"
        row.resolved_at = resolved_at
        row.last_seen_at = resolved_at
        self.repository.add(
            IncidentEvent(
                id=uuid4(),
                incident_id=row.id,
                fingerprint=row.fingerprint,
                observed_at=resolved_at,
                transition="cleared",
                result={"rule": row.rule, "status": "healthy", "reason": reason},
                policy={"source": "remediation_verification"},
                evidence={"resolved_by": str(actor_id)},
            )
        )
        record_event(
            self.session,
            AuditCreate(
                actor_id=actor_id,
                action="incident.resolved",
                resource_type="incident",
                resource_id=row.id,
                request_id=row.id,
            ),
        )
        return IncidentView.model_validate(row)

    def list_incidents(self, limit: int = 50, status: str | None = None) -> list[IncidentView]:
        if not 1 <= limit <= 100 or status not in {None, "open", "resolved"}:
            raise ValueError("Invalid incident query")
        return [
            IncidentView.model_validate(row)
            for row in self.repository.list_incidents(limit, status)
        ]

    def history(self, incident_id: UUID, limit: int = 100) -> list[dict[str, Any]]:
        if not 1 <= limit <= 100:
            raise ValueError("Invalid history query")
        return self.repository.history(incident_id, limit)

    def related(self, incident_id: UUID, start: datetime, end: datetime) -> RelatedHistory:
        if not start.tzinfo or not end.tzinfo or not 0 <= (end - start).total_seconds() <= 4200:
            raise ValueError("Invalid correlation window")
        incident = self.get(incident_id)
        rows = self.repository.related(incident.group, incident.job_id, start, end)
        return RelatedHistory(
            records=[
                RelatedEvaluation(
                    id=row.id,
                    result=RuleResult.model_validate(row.result),
                    snapshot=ReliabilitySnapshot.model_validate(row.evidence),
                )
                for row in rows[:40]
            ],
            truncated=len(rows) > 40,
        )
