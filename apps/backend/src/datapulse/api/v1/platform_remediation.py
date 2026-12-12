"""Controlled remediation policies, scenarios, and recovery verification endpoints."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Response
from pydantic import AwareDatetime, Field

from datapulse.api.v1.platform_common import (
    DEMO_INCIDENT_ID,
    DEMO_JOB_ID,
    RemediationScenario,
    StrictModel,
    build_recovery_checks,
    build_remediation_scenarios,
)
from datapulse.modules.remediation.public import (
    POLICIES,
    ActionCommand,
    ActionKind,
    ActionPolicy,
    CheckName,
    PolicyViolation,
    RecoveryCheck,
    RecoveryVerification,
    evaluate_policy,
)

router = APIRouter(prefix="/platform/remediation", tags=["platform-remediation"])


class RemediationWorkspaceResponse(StrictModel):
    generated_at: AwareDatetime
    source: Literal["simulation"] = "simulation"
    policies: tuple[ActionPolicy, ...]
    scenarios: tuple[RemediationScenario, ...]
    required_recovery_checks: tuple[CheckName, ...]


class RemediationSimulationRequest(StrictModel):
    action: ActionKind = "restart_workload"
    target: str = Field(default="consumer", min_length=1, max_length=80)
    desired_replicas: int | None = Field(default=None, ge=1, le=20, strict=True)
    current_replicas: int | None = Field(default=None, ge=1, le=20, strict=True)
    record_count: int | None = Field(default=None, ge=1, le=100000, strict=True)
    job_id: str | None = None
    message: str | None = Field(default=None, max_length=200)
    operator_actor: str = Field(default="operator-1", min_length=1, max_length=64)
    approver_actor: str | None = Field(default="approver-2", max_length=64)
    approved: bool = True
    api_response_ok: bool = True
    unhealthy_checks: tuple[CheckName, ...] = ()


class RemediationSimulationResponse(StrictModel):
    generated_at: AwareDatetime
    source: Literal["simulation"] = "simulation"
    outcome: Literal[
        "policy_rejected",
        "blocked_needs_approval",
        "blocked_self_approval",
        "execution_failed",
        "verification_failed",
        "verified",
    ]
    action: ActionKind
    target: str
    policy: ActionPolicy | None = None
    executed: bool
    api_response_ok: bool
    recovery_verified: bool
    rollback_procedure: str
    reason: str
    checks: tuple[RecoveryCheck, ...]


@router.get(
    "",
    response_model=RemediationWorkspaceResponse,
    operation_id="get_platform_remediation",
)
async def get_platform_remediation(response: Response) -> RemediationWorkspaceResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    return RemediationWorkspaceResponse(
        generated_at=now,
        policies=tuple(POLICIES.values()),
        scenarios=build_remediation_scenarios(now),
        required_recovery_checks=(
            "pipeline_health",
            "consumer_lag",
            "data_freshness",
            "processing_success",
            "data_completeness",
            "downstream_health",
        ),
    )


@router.post(
    "/simulate",
    response_model=RemediationSimulationResponse,
    operation_id="simulate_platform_remediation",
)
async def simulate_platform_remediation(
    payload: RemediationSimulationRequest, response: Response
) -> RemediationSimulationResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    params: dict[str, int | str | bool] = {}
    if payload.action == "scale_workload":
        params["current_replicas"] = payload.current_replicas or 1
        params["desired_replicas"] = payload.desired_replicas or 2
    elif payload.action == "reprocess_records":
        params["record_count"] = payload.record_count or 100
    elif payload.action == "retry_processing_job":
        params["job_id"] = payload.job_id or str(DEMO_JOB_ID)
    elif payload.action == "notify_operators" and payload.message:
        params["message"] = payload.message

    try:
        command = ActionCommand(
            incident_id=DEMO_INCIDENT_ID,
            action=payload.action,
            target=payload.target,
            parameters=params,
        )
        policy = evaluate_policy(command)
    except (PolicyViolation, ValueError) as error:
        return RemediationSimulationResponse(
            generated_at=now,
            outcome="policy_rejected",
            action=payload.action,
            target=payload.target,
            policy=POLICIES.get(payload.action),
            executed=False,
            api_response_ok=False,
            recovery_verified=False,
            rollback_procedure="none",
            reason=str(error),
            checks=(),
        )

    if policy.requires_approval and not payload.approved:
        return RemediationSimulationResponse(
            generated_at=now,
            outcome="blocked_needs_approval",
            action=payload.action,
            target=payload.target,
            policy=policy,
            executed=False,
            api_response_ok=False,
            recovery_verified=False,
            rollback_procedure=policy.rollback,
            reason="Disruptive actions are blocked until an authorized approver approves.",
            checks=(),
        )

    if policy.disruptive and payload.approver_actor == payload.operator_actor:
        return RemediationSimulationResponse(
            generated_at=now,
            outcome="blocked_self_approval",
            action=payload.action,
            target=payload.target,
            policy=policy,
            executed=False,
            api_response_ok=False,
            recovery_verified=False,
            rollback_procedure=policy.rollback,
            reason=(
                "Self-approval is forbidden: approver actor must differ from proposing operator."
            ),
            checks=(),
        )

    if not payload.api_response_ok:
        return RemediationSimulationResponse(
            generated_at=now,
            outcome="execution_failed",
            action=payload.action,
            target=payload.target,
            policy=policy,
            executed=True,
            api_response_ok=False,
            recovery_verified=False,
            rollback_procedure=policy.rollback,
            reason="Provider rejected the execution request; initiate rollback procedure.",
            checks=build_recovery_checks(
                now,
                unhealthy={"pipeline_health", "processing_success"},
                evidence_prefix="failed after provider execution error",
            ),
        )

    checks = build_recovery_checks(
        now,
        unhealthy=set(payload.unhealthy_checks),
        evidence_prefix="evaluated in remediation policy simulator",
    )
    verification = RecoveryVerification(checked_at=now, checks=checks, api_response_ok=True)
    if not verification.successful:
        return RemediationSimulationResponse(
            generated_at=now,
            outcome="verification_failed",
            action=payload.action,
            target=payload.target,
            policy=policy,
            executed=True,
            api_response_ok=True,
            recovery_verified=False,
            rollback_procedure=policy.rollback,
            reason=(
                "Provider API returned 200 OK, but recovery verification failed because one or "
                "more of the 6 required health checks remain unhealthy."
            ),
            checks=checks,
        )

    return RemediationSimulationResponse(
        generated_at=now,
        outcome="verified",
        action=payload.action,
        target=payload.target,
        policy=policy,
        executed=True,
        api_response_ok=True,
        recovery_verified=True,
        rollback_procedure=policy.rollback,
        reason=(
            "Action approved, executed under policy guardrails, and verified across all 6 checks."
        ),
        checks=checks,
    )
