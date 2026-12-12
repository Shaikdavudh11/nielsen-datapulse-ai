from datetime import UTC, datetime
from typing import Literal, Protocol, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

Permission = Literal["remediation.propose", "remediation.approve", "remediation.execute"]
ActionKind = Literal[
    "restart_workload",
    "retry_processing_job",
    "scale_workload",
    "reprocess_records",
    "notify_operators",
]
ActionState = Literal[
    "proposed",
    "approved",
    "rejected",
    "succeeded",
    "failed",
    "verification_failed",
]
CheckName = Literal[
    "pipeline_health",
    "consumer_lag",
    "data_freshness",
    "processing_success",
    "data_completeness",
    "downstream_health",
]
CheckStatus = Literal["healthy", "unhealthy", "unknown"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Principal(StrictModel):
    actor_id: UUID
    permissions: tuple[Permission, ...] = ()

    def can(self, permission: Permission) -> bool:
        return permission in self.permissions


class ActionCommand(StrictModel):
    incident_id: UUID
    investigation_id: UUID | None = None
    action: ActionKind
    target: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9][a-z0-9_.:-]*$")
    parameters: dict[str, int | str | bool] = Field(default_factory=dict, max_length=8)


class ActionPolicy(StrictModel):
    version: Literal[1] = 1
    action: ActionKind
    disruptive: bool
    requires_approval: bool
    allowed_targets: tuple[str, ...]
    required_permission: Permission = "remediation.execute"
    rollback: Literal["none", "restart_workload", "scale_previous", "manual_recovery"]
    max_scale_replicas: int | None = Field(default=None, ge=1, le=20)
    max_reprocess_records: int | None = Field(default=None, ge=1, le=100000)

    @model_validator(mode="after")
    def disruptive_actions_need_approval(self) -> Self:
        if self.disruptive and not self.requires_approval:
            raise ValueError("Disruptive actions require approval")
        return self


class Approval(StrictModel):
    actor_id: UUID
    approved_at: AwareDatetime
    reason: str = Field(min_length=1, max_length=240)


class ActionEventView(StrictModel):
    id: int
    action_id: UUID
    occurred_at: AwareDatetime
    transition: Literal[
        "proposed",
        "approved",
        "rejected",
        "execution_started",
        "execution_failed",
        "verification_succeeded",
        "verification_failed",
    ]
    actor_id: UUID
    details: dict[str, object]


class RecoveryCheck(StrictModel):
    name: CheckName
    status: CheckStatus
    observed_at: AwareDatetime
    evidence: str = Field(min_length=1, max_length=240)


class RecoveryVerification(StrictModel):
    checked_at: AwareDatetime
    checks: tuple[RecoveryCheck, ...] = Field(min_length=1, max_length=12)
    api_response_ok: bool = False

    @property
    def successful(self) -> bool:
        required: set[CheckName] = {
            "pipeline_health",
            "consumer_lag",
            "data_freshness",
            "processing_success",
            "data_completeness",
            "downstream_health",
        }
        observed: dict[CheckName, CheckStatus] = {check.name: check.status for check in self.checks}
        return set(observed) >= required and all(observed[name] == "healthy" for name in required)


class ExecutionResult(StrictModel):
    accepted: bool
    executed_at: AwareDatetime
    provider: Literal["simulation", "kubernetes", "processing", "notification"]
    message: str = Field(min_length=1, max_length=240)
    rollback_procedure: str | None = Field(default=None, max_length=240)
    api_response_ok: bool = False


class RemediationAction(StrictModel):
    id: UUID
    incident_id: UUID
    investigation_id: UUID | None
    action: ActionKind
    target: str
    parameters: dict[str, int | str | bool]
    state: ActionState
    created_by: UUID
    created_at: AwareDatetime
    expires_at: AwareDatetime
    policy: ActionPolicy
    policy_digest: str
    approval: Approval | None = None
    execution: ExecutionResult | None = None
    verification: RecoveryVerification | None = None
    recovery_procedure: str | None = None
    events: list[ActionEventView] = Field(default_factory=list)

    @field_validator("created_at", "expires_at", mode="after")
    @classmethod
    def utc_required(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone aware")
        return value.astimezone(UTC)


class ActionExecutor(Protocol):
    def execute(self, action: RemediationAction) -> ExecutionResult:
        """Execute through a bounded adapter; no shell or arbitrary target selection."""


class RecoveryVerifier(Protocol):
    def verify(self, action: RemediationAction, execution: ExecutionResult) -> RecoveryVerification:
        """Collect post-action health evidence; API success alone is insufficient."""
