import json
from hashlib import sha256
from typing import Any

from datapulse.modules.remediation.contracts import ActionCommand, ActionKind, ActionPolicy


class PolicyViolation(ValueError):
    pass


POLICIES: dict[ActionKind, ActionPolicy] = {
    "restart_workload": ActionPolicy(
        action="restart_workload",
        disruptive=True,
        requires_approval=True,
        allowed_targets=("api", "consumer", "frontend"),
        rollback="manual_recovery",
    ),
    "retry_processing_job": ActionPolicy(
        action="retry_processing_job",
        disruptive=True,
        requires_approval=True,
        allowed_targets=("job",),
        rollback="none",
    ),
    "scale_workload": ActionPolicy(
        action="scale_workload",
        disruptive=True,
        requires_approval=True,
        allowed_targets=("api", "consumer", "frontend"),
        rollback="scale_previous",
        max_scale_replicas=5,
    ),
    "reprocess_records": ActionPolicy(
        action="reprocess_records",
        disruptive=True,
        requires_approval=True,
        allowed_targets=("dlq",),
        rollback="manual_recovery",
        max_reprocess_records=10000,
    ),
    "notify_operators": ActionPolicy(
        action="notify_operators",
        disruptive=False,
        requires_approval=False,
        allowed_targets=("oncall", "dataops"),
        rollback="none",
    ),
}


def policy_digest(policy: ActionPolicy) -> str:
    return sha256(policy.model_dump_json().encode()).hexdigest()


def evaluate_policy(command: ActionCommand) -> ActionPolicy:
    policy = POLICIES[command.action]
    target_kind = command.target.split(":", 1)[0]
    if target_kind not in policy.allowed_targets:
        raise PolicyViolation("Target is not approved for this action")
    _validate_parameters(command, policy)
    return policy


def _validate_parameters(command: ActionCommand, policy: ActionPolicy) -> None:
    params: dict[str, Any] = dict(command.parameters)
    if command.action == "scale_workload":
        desired, current = params.get("desired_replicas"), params.get("current_replicas")
        if not isinstance(desired, int) or not isinstance(current, int):
            raise PolicyViolation("Scale actions require current and desired replicas")
        if desired < 1 or current < 1 or desired > (policy.max_scale_replicas or 0):
            raise PolicyViolation("Scale target is outside the approved range")
        if desired == current:
            raise PolicyViolation("Scale action must change replica count")
    elif command.action == "reprocess_records":
        count = params.get("record_count")
        if not isinstance(count, int) or count < 1 or count > (policy.max_reprocess_records or 0):
            raise PolicyViolation("Reprocess record count is outside the approved range")
    elif command.action == "retry_processing_job":
        if command.target != "job" or not isinstance(params.get("job_id"), str):
            raise PolicyViolation("Retry actions require a fixed job target and job_id")
    elif command.action == "restart_workload":
        if params:
            raise PolicyViolation("Restart actions do not accept free-form parameters")
    elif command.action == "notify_operators":
        message = params.get("message")
        if message is not None and (not isinstance(message, str) or len(message) > 200):
            raise PolicyViolation("Operator notification message is invalid")
    # Guard against ad hoc nested payload smuggling in JSONB parameters.
    json.dumps(params, sort_keys=True)
