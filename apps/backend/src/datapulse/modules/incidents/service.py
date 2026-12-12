"""Only trusted internal observations enter here; no unauthenticated mutation route."""

import json
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from datapulse.core.reliability_config import ReliabilityPolicy, RuleName
from datapulse.modules.incidents.contracts import (
    Decision,
    EvaluationReport,
    IncidentView,
    Transition,
)
from datapulse.modules.incidents.models import Incident, IncidentEvent
from datapulse.modules.incidents.repository import IncidentRepository
from datapulse.modules.telemetry.public import ReliabilitySnapshot, RuleResult, evaluate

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
        return "resolved"
    return "unchanged"


class IncidentService:
    def __init__(self, session: Session) -> None:
        self.repository = IncidentRepository(session)

    def evaluate(
        self, snapshot: ReliabilitySnapshot, policy: ReliabilityPolicy
    ) -> EvaluationReport:
        repo, decisions = self.repository, []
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
            elif change == "resolved" and active:
                active.status, active.resolved_at = "resolved", snapshot.observed_at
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
            decisions.append(
                Decision(
                    result=result, transition=change, incident_id=active.id if active else None
                )
            )
        return EvaluationReport(observed_at=snapshot.observed_at, decisions=decisions)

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
