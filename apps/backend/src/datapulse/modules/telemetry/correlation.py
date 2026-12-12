"""Redacted, timestamped correlation contracts shared through telemetry's public API."""

import json
from hashlib import sha256
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

SignalKind = Literal[
    "metric", "log", "kubernetes_event", "kafka_status", "etl_history", "deployment"
]
KINDS: tuple[SignalKind, ...] = (
    "metric",
    "log",
    "kubernetes_event",
    "kafka_status",
    "etl_history",
    "deployment",
)
SignalCode = Literal[
    "cpu_high",
    "memory_high",
    "lag_high",
    "consumer_unavailable",
    "broker_probe_failed",
    "etl_failed",
    "input_missing",
    "schema_rejected",
    "duplicate_records",
    "dataset_incomplete",
    "source_failed",
    "consumer_failed",
    "oom_killed",
    "crash_loop",
    "image_pull_failed",
    "failed_scheduling",
    "deployment_changed",
    "component_healthy",
    "throughput_low",
    "pipeline_stale",
    "invalid_artifact",
    "digest_mismatch",
    "storage_unavailable",
    "database_connection_failed",
    "downstream_unavailable",
    "remediation_failed",
]
ALLOWED = {
    "metric": {
        "cpu_high",
        "memory_high",
        "lag_high",
        "input_missing",
        "schema_rejected",
        "duplicate_records",
        "dataset_incomplete",
        "throughput_low",
        "pipeline_stale",
    },
    "log": {
        "consumer_failed",
        "etl_failed",
        "source_failed",
        "component_healthy",
        "storage_unavailable",
        "database_connection_failed",
        "downstream_unavailable",
        "remediation_failed",
    },
    "kubernetes_event": {
        "oom_killed",
        "crash_loop",
        "image_pull_failed",
        "failed_scheduling",
        "component_healthy",
    },
    "kafka_status": {
        "lag_high",
        "consumer_unavailable",
        "broker_probe_failed",
        "component_healthy",
    },
    "etl_history": {
        "etl_failed",
        "input_missing",
        "schema_rejected",
        "invalid_artifact",
        "digest_mismatch",
        "duplicate_records",
        "storage_unavailable",
        "database_connection_failed",
        "remediation_failed",
        "component_healthy",
    },
    "deployment": {"deployment_changed"},
}


class Signal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    id: str = ""
    kind: SignalKind
    component: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    code: SignalCode
    observed_at: AwareDatetime
    collected_at: AwareDatetime
    group: str | None = Field(default=None, pattern=r"^[a-z0-9-]{1,80}$")
    job_id: UUID | None = None
    value: float | None = Field(default=None, ge=0, strict=True)
    threshold: float | None = Field(default=None, ge=0, strict=True)
    unit: Literal["records", "records_per_second", "seconds", "ratio", "cores", "count", "none"] = (
        "none"
    )
    reference: str = Field(pattern=r"^[a-z0-9:_-]{1,128}$")
    origin: Literal["observed", "simulation"] = "observed"

    @model_validator(mode="after")
    def valid_signal(self) -> Self:
        if self.code not in ALLOWED[self.kind]:
            raise ValueError("Signal code is not valid for its source")
        if self.kind == "metric" or self.code == "lag_high":
            if self.value is None or self.threshold is None or self.unit == "none":
                raise ValueError("Metric signals require a value, threshold and unit")
            units = {
                "cpu_high": "cores",
                "memory_high": "ratio",
                "lag_high": "records",
                "input_missing": "records",
                "schema_rejected": "count",
                "duplicate_records": "records",
                "dataset_incomplete": "ratio",
                "throughput_low": "records_per_second",
                "pipeline_stale": "seconds",
            }
            if self.unit != units[self.code]:
                raise ValueError("Measurement unit does not match its signal code")
            low = self.code in {"throughput_low", "dataset_incomplete"}
            if not (self.value < self.threshold if low else self.value > self.threshold):
                raise ValueError("Measurement does not substantiate the claimed breach")
        # Equivalent observations retain identity across collection/replay and source mirrors.
        payload = self.model_dump(mode="json", exclude={"id", "collected_at", "reference"})
        identity = (
            "s-"
            + sha256(
                json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
        )
        if self.id and self.id != identity:
            raise ValueError("Signal digest does not match its evidence")
        object.__setattr__(self, "id", identity)
        return self


class Coverage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: SignalKind
    status: Literal["available", "partial", "unavailable", "disabled"]
    reason: Literal[
        "collected", "not_configured", "not_available", "no_job", "truncated", "partial_history"
    ]


class SignalBundle(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    signals: tuple[Signal, ...] = Field(max_length=120)
    coverage: tuple[Coverage, ...] = Field(max_length=6)
    origin: Literal["observed", "simulation"] = "observed"

    @model_validator(mode="after")
    def valid_bundle(self) -> Self:
        if len({c.kind for c in self.coverage}) != len(self.coverage):
            raise ValueError("Duplicate source coverage")
        if any(s.origin != self.origin for s in self.signals):
            raise ValueError("Cannot mix simulation with observed evidence")
        return self
