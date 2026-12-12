"""Run synthetic remediation scenarios without mutating infrastructure."""

import argparse
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from datapulse.modules.remediation.public import (
    ActionCommand,
    CheckName,
    CheckStatus,
    ExecutionResult,
    RecoveryCheck,
    RecoveryVerification,
    evaluate_policy,
)

CHECKS: tuple[CheckName, ...] = (
    "pipeline_health",
    "consumer_lag",
    "data_freshness",
    "processing_success",
    "data_completeness",
    "downstream_health",
)


def verification(statuses: dict[CheckName, CheckStatus]) -> RecoveryVerification:
    now = datetime(2026, 12, 13, tzinfo=UTC)
    return RecoveryVerification(
        checked_at=now,
        api_response_ok=True,
        checks=tuple(
            RecoveryCheck(
                name=name,
                status=statuses.get(name, "healthy"),
                observed_at=now,
                evidence=f"synthetic {name} check",
            )
            for name in CHECKS
        ),
    )


def scenario(name: str, statuses: dict[CheckName, CheckStatus]) -> dict[str, object]:
    command = ActionCommand(
        incident_id=uuid4(),
        action="restart_workload",
        target="consumer",
        parameters={},
    )
    policy = evaluate_policy(command)
    execution = ExecutionResult(
        accepted=True,
        executed_at=datetime(2026, 12, 13, tzinfo=UTC),
        provider="simulation",
        message="synthetic restart accepted",
        rollback_procedure="manual operator rollback: inspect consumer deployment and restart",
        api_response_ok=True,
    )
    checked = verification(statuses)
    return {
        "scenario": name,
        "incident_id": str(command.incident_id),
        "approval_required": policy.requires_approval,
        "disruptive": policy.disruptive,
        "provider_accepted": execution.accepted,
        "api_response_ok": execution.api_response_ok,
        "recovery_verified": checked.successful,
        "checks": [check.model_dump(mode="json") for check in checked.checks],
        "rollback_or_recovery": execution.rollback_procedure,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(
        json.dumps(
            {
                "verification": "Synthetic fixtures only; no infrastructure modified",
                "operator_actor_id": str(UUID(int=1)),
                "approver_actor_id": str(UUID(int=2)),
                "scenarios": [
                    scenario("successful_restart_recovery", {}),
                    scenario(
                        "unsuccessful_recovery_api_ok_but_health_failed",
                        {
                            "consumer_lag": "unhealthy",
                            "data_freshness": "unknown",
                            "downstream_health": "unhealthy",
                        },
                    ),
                ],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
