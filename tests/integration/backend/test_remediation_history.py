"""Persisted remediation approval, execution history and recovery verification."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.audit.models import AuditLog
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.remediation.models import RemediationActionEvent
from datapulse.modules.remediation.public import (
    ActionCommand,
    ExecutionResult,
    PermissionDenied,
    Principal,
    RecoveryCheck,
    RecoveryVerification,
    RemediationService,
)
from datapulse.modules.telemetry.public import ReliabilitySnapshot


def actor(*permissions: str) -> Principal:
    return Principal(actor_id=uuid4(), permissions=permissions)


def incident(database) -> tuple[object, str]:
    db, _, _ = database
    now = datetime.now(UTC)
    group = f"remediate-{uuid4().hex}"
    snapshot = ReliabilitySnapshot(
        observed_at=now,
        group=group,
        job_id=uuid4(),
        coverage_start=now - timedelta(seconds=600),
        heartbeat_at=now,
        consumer_running=True,
        lag=2000,
        last_processed_at=now,
        failed=False,
        schema_drift=0,
        duplicates=0,
        missing=0,
        stored_in_window=10,
        completeness=1,
    )
    with db.transaction() as session:
        report = IncidentService(session).evaluate(snapshot, ReliabilityPolicy())
    opened = next(d for d in report.decisions if d.result.rule == "consumer_lag")
    assert opened.incident_id is not None
    return db, str(opened.incident_id)


class SuccessfulExecutor:
    def execute(self, action):
        return ExecutionResult(
            accepted=True,
            executed_at=datetime.now(UTC),
            provider="simulation",
            message=f"{action.action} accepted",
            rollback_procedure="manual recovery: restart consumer again after inspection",
            api_response_ok=True,
        )


class Verifier:
    def __init__(self, status: str = "healthy") -> None:
        self.status = status

    def verify(self, action, execution):
        now = datetime.now(UTC)
        return RecoveryVerification(
            checked_at=now,
            api_response_ok=execution.api_response_ok,
            checks=tuple(
                RecoveryCheck(
                    name=name,
                    status=self.status if name == "downstream_health" else "healthy",
                    observed_at=now,
                    evidence=f"{action.target} synthetic {name}",
                )
                for name in (
                    "pipeline_health",
                    "consumer_lag",
                    "data_freshness",
                    "processing_success",
                    "data_completeness",
                    "downstream_health",
                )
            ),
        )


def test_remediation_requires_approval_records_history_and_audit(database):
    db, incident_id = incident(database)
    requester = actor("remediation.propose")
    approver = actor("remediation.approve")
    operator = actor("remediation.execute")
    service = RemediationService(db)
    proposed = service.propose(
        ActionCommand(
            incident_id=incident_id,
            action="restart_workload",
            target="consumer",
            parameters={},
        ),
        requester,
    )
    with pytest.raises(PermissionDenied):
        service.execute(proposed.id, operator, SuccessfulExecutor(), Verifier())
    approved = service.approve(proposed.id, approver, "correlated consumer restart reviewed")
    assert approved.approval and approved.state == "approved"
    result = service.execute(approved.id, operator, SuccessfulExecutor(), Verifier())
    assert result.state == "succeeded"
    assert result.verification and result.verification.successful
    assert [event.transition for event in result.events] == [
        "proposed",
        "approved",
        "execution_started",
        "verification_succeeded",
    ]
    with db.transaction() as session:
        audit_actions = {
            row.action
            for row in session.scalars(select(AuditLog).where(AuditLog.resource_id == result.id))
        }
        assert audit_actions == {
            "remediation.proposed",
            "remediation.approved",
            "remediation.succeeded",
        }


def test_api_success_without_downstream_recovery_is_unsuccessful(database):
    db, incident_id = incident(database)
    service = RemediationService(db)
    proposed = service.propose(
        ActionCommand(
            incident_id=incident_id,
            action="scale_workload",
            target="consumer",
            parameters={"current_replicas": 1, "desired_replicas": 2},
        ),
        actor("remediation.propose"),
    )
    approved = service.approve(proposed.id, actor("remediation.approve"), "scale within policy")
    result = service.execute(
        approved.id,
        actor("remediation.execute"),
        SuccessfulExecutor(),
        Verifier("unhealthy"),
    )
    assert result.state == "verification_failed"
    assert result.execution and result.execution.api_response_ok
    assert result.verification and not result.verification.successful


def test_remediation_events_are_append_only(database):
    db, incident_id = incident(database)
    result = RemediationService(db).propose(
        ActionCommand(
            incident_id=incident_id,
            action="notify_operators",
            target="oncall",
            parameters={"message": "investigate consumer lag"},
        ),
        actor("remediation.propose"),
    )
    with pytest.raises(DBAPIError), db.transaction() as session:
        session.execute(
            text("UPDATE remediation_action_events SET transition='rejected' WHERE action_id=:id"),
            {"id": result.id},
        )
    with db.transaction() as session:
        event = session.scalar(
            select(RemediationActionEvent).where(RemediationActionEvent.action_id == result.id)
        )
        assert event.transition == "proposed"
