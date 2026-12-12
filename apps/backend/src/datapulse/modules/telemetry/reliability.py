"""Pure rules. Time, measurements and policy are explicit inputs; no I/O or LLM."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from datapulse.core.reliability_config import RULES, ReliabilityPolicy, RuleName


class ReliabilitySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    observed_at: AwareDatetime
    group: str = Field(pattern=r"^[a-z0-9-]{1,80}$")
    job_id: UUID | None = None
    coverage_start: AwareDatetime | None = None
    heartbeat_at: AwareDatetime | None = None
    consumer_running: bool = False
    lag: int | None = Field(default=None, ge=0)
    last_processed_at: AwareDatetime | None = None
    failed: bool | None = None
    schema_drift: int | None = Field(default=None, ge=0)
    duplicates: int | None = Field(default=None, ge=0)
    missing: int | None = Field(default=None, ge=0)
    stored_in_window: int | None = Field(default=None, ge=0)
    completeness: float | None = Field(default=None, ge=0, le=1)


class RuleResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    rule: RuleName
    status: Literal["healthy", "breached", "unknown", "disabled"]
    severity: Literal["warning", "critical"]
    value: float | None
    threshold: float
    reason: Literal["measured", "evidence_unavailable", "policy_disabled"]


def evaluate(snapshot: ReliabilitySnapshot, policy: ReliabilityPolicy) -> list[RuleResult]:
    now = snapshot.observed_at
    covered = (
        snapshot.coverage_start is not None
        and (now - snapshot.coverage_start).total_seconds() >= policy.window_seconds
    )
    heartbeat_age = (now - snapshot.heartbeat_at).total_seconds() if snapshot.heartbeat_at else -1
    lag = (
        snapshot.lag
        if (snapshot.consumer_running and 0 <= heartbeat_age < policy.heartbeat_max_seconds)
        else None
    )
    freshness = (
        (now - snapshot.last_processed_at).total_seconds()
        if (snapshot.last_processed_at and snapshot.last_processed_at <= now)
        else None
    )
    values: dict[RuleName, tuple[float | None, float, bool]] = {
        "consumer_lag": (lag, policy.max_lag, False),
        "pipeline_freshness": (freshness, policy.max_freshness_seconds, False),
        "etl_failure": (float(snapshot.failed) if snapshot.failed is not None else None, 0, False),
        "schema_drift": (
            snapshot.schema_drift if covered else None,
            policy.max_schema_drift,
            False,
        ),
        "duplicate_records": (
            snapshot.duplicates if covered else None,
            policy.max_duplicates,
            False,
        ),
        "missing_records": (snapshot.missing, policy.max_missing, False),
        "processing_throughput": (
            snapshot.stored_in_window / policy.window_seconds
            if covered and snapshot.stored_in_window is not None
            else None,
            policy.min_throughput,
            True,
        ),
        "dataset_completeness": (snapshot.completeness, policy.min_completeness, True),
    }
    results = []
    for rule in RULES:
        value, threshold, minimum = values[rule]
        status: Literal["healthy", "breached", "unknown", "disabled"]
        if rule not in policy.enabled:
            status = "disabled"
        elif value is None:
            status = "unknown"
        else:
            status = (
                "breached" if (value < threshold if minimum else value > threshold) else "healthy"
            )
        results.append(
            RuleResult(
                rule=rule,
                status=status,
                severity="critical"
                if rule
                in {"etl_failure", "schema_drift", "missing_records", "dataset_completeness"}
                else "warning",
                value=value,
                threshold=threshold,
                reason="policy_disabled"
                if status == "disabled"
                else ("evidence_unavailable" if status == "unknown" else "measured"),
            )
        )
    return results
