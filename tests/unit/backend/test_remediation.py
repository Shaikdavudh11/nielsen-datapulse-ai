from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from datapulse.modules.remediation.policy import PolicyViolation
from datapulse.modules.remediation.public import (
    ActionCommand,
    ExecutionResult,
    PermissionDenied,
    Principal,
    RecoveryCheck,
    RecoveryVerification,
    RemediationAction,
    RemediationService,
    evaluate_policy,
)


def principal(*permissions):
    return Principal(actor_id=uuid4(), permissions=permissions)


def action(**changes):
    now = datetime.now(UTC)
    requester = changes.pop("requester", uuid4())
    command = ActionCommand(
        incident_id=uuid4(),
        action="restart_workload",
        target="consumer",
        parameters={},
    )
    policy = evaluate_policy(command)
    values = dict(
        id=uuid4(),
        incident_id=command.incident_id,
        investigation_id=None,
        action=command.action,
        target=command.target,
        parameters=command.parameters,
        state="proposed",
        created_by=requester,
        created_at=now,
        expires_at=now + timedelta(hours=1),
        policy=policy,
        policy_digest="0" * 64,
    )
    values.update(changes)
    return RemediationAction(**values)


def test_disruptive_actions_require_explicit_human_approval_before_execution() -> None:
    operator = principal("remediation.execute")
    service = RemediationService.__new__(RemediationService)
    with pytest.raises(PermissionDenied):
        service._assert_executable(action(), operator)


def test_requester_cannot_execute_own_disruptive_action_after_approval() -> None:
    requester = principal("remediation.execute")
    approved = action(
        requester=requester.actor_id,
        state="approved",
        approval={
            "actor_id": uuid4(),
            "approved_at": datetime.now(UTC),
            "reason": "reviewed evidence",
        },
    )
    service = RemediationService.__new__(RemediationService)
    with pytest.raises(PermissionDenied):
        service._assert_executable(approved, requester)


def test_policy_rejects_unapproved_targets_and_excessive_scale() -> None:
    with pytest.raises(PolicyViolation):
        evaluate_policy(
            ActionCommand(
                incident_id=uuid4(),
                action="restart_workload",
                target="postgres",
                parameters={},
            )
        )
    with pytest.raises(PolicyViolation):
        evaluate_policy(
            ActionCommand(
                incident_id=uuid4(),
                action="scale_workload",
                target="consumer",
                parameters={"current_replicas": 2, "desired_replicas": 99},
            )
        )


def test_recovery_requires_all_health_dimensions_not_only_api_success() -> None:
    now = datetime.now(UTC)
    verification = RecoveryVerification(
        checked_at=now,
        api_response_ok=True,
        checks=(
            RecoveryCheck(
                name="pipeline_health", status="healthy", observed_at=now, evidence="ok"
            ),
            RecoveryCheck(name="consumer_lag", status="healthy", observed_at=now, evidence="ok"),
            RecoveryCheck(name="data_freshness", status="healthy", observed_at=now, evidence="ok"),
            RecoveryCheck(
                name="processing_success", status="healthy", observed_at=now, evidence="ok"
            ),
            RecoveryCheck(
                name="data_completeness", status="healthy", observed_at=now, evidence="ok"
            ),
            RecoveryCheck(
                name="downstream_health", status="unhealthy", observed_at=now, evidence="5xx"
            ),
        ),
    )
    assert verification.api_response_ok is True
    assert verification.successful is False


def test_executor_results_are_bounded_and_include_recovery_procedure() -> None:
    result = ExecutionResult(
        accepted=True,
        executed_at=datetime.now(UTC),
        provider="simulation",
        message="restart accepted",
        rollback_procedure="manual recovery: inspect workload health before retrying",
        api_response_ok=True,
    )
    assert result.rollback_procedure.startswith("manual recovery")
