"""Versioned deterministic policy, shared with central environment configuration."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RuleName = Literal[
    "consumer_lag",
    "pipeline_freshness",
    "etl_failure",
    "schema_drift",
    "duplicate_records",
    "missing_records",
    "processing_throughput",
    "dataset_completeness",
]
RULES: tuple[RuleName, ...] = (
    "consumer_lag",
    "pipeline_freshness",
    "etl_failure",
    "schema_drift",
    "duplicate_records",
    "missing_records",
    "processing_throughput",
    "dataset_completeness",
)


class ReliabilityPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    version: Literal[1] = 1
    enabled: tuple[RuleName, ...] = RULES
    window_seconds: int = Field(default=300, ge=10, le=86400, strict=True)
    heartbeat_max_seconds: int = Field(default=30, ge=1, le=300, strict=True)
    max_lag: int = Field(default=1000, ge=0, strict=True)
    max_freshness_seconds: float = Field(default=300, ge=0)
    max_schema_drift: int = Field(default=0, ge=0, strict=True)
    max_duplicates: int = Field(default=0, ge=0, strict=True)
    max_missing: int = Field(default=0, ge=0, strict=True)
    min_throughput: float = Field(default=0.01, ge=0)
    min_completeness: float = Field(default=1, ge=0, le=1)
