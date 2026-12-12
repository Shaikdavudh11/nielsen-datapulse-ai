from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from datapulse.core.reliability_config import RuleName
from datapulse.modules.investigation.public import RootCauseAnalysis
from datapulse.modules.telemetry.public import ReliabilitySnapshot, RuleResult

ScenarioName = Literal[
    "kafka_consumer_stops",
    "consumer_lag_increases",
    "producer_stops",
    "etl_processing_fails",
    "schema_changes",
    "duplicate_records_appear",
    "dataset_becomes_incomplete",
    "kubernetes_pod_crashes",
    "cpu_or_memory_exhaustion",
    "storage_becomes_unavailable",
    "database_connection_fails",
    "downstream_service_unavailable",
    "resource_consumption_increases",
    "remediation_fails",
    "pipeline_recovers_successfully",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class ScenarioExpectation(StrictModel):
    expected_rules: tuple[RuleName, ...] = ()
    expected_mechanism: str | None = Field(default=None, max_length=80)
    expected_impacts: dict[str, str] = Field(default_factory=dict)
    expected_remediation_success: bool | None = None
    expected_recovery_verified: bool


class ScenarioMeasurement(StrictModel):
    detection_time_seconds: float = Field(ge=0)
    investigation_time_seconds: float = Field(ge=0)
    diagnosis_accuracy: float = Field(ge=0, le=1)
    downstream_impact_accuracy: float = Field(ge=0, le=1)
    remediation_success: bool | None
    recovery_verified: bool
    false_positives: int = Field(ge=0)
    detected_rules: tuple[RuleName, ...]
    leading_mechanism: str | None = Field(default=None, max_length=80)


class FailureScenarioResult(StrictModel):
    name: ScenarioName
    title: str = Field(min_length=1, max_length=120)
    source: Literal["simulation"] = "simulation"
    injected_at: AwareDatetime
    detected_at: AwareDatetime
    investigated_at: AwareDatetime
    snapshot: ReliabilitySnapshot
    rule_results: tuple[RuleResult, ...]
    analysis: RootCauseAnalysis
    expectation: ScenarioExpectation
    measurement: ScenarioMeasurement
    limitations: tuple[str, ...] = Field(max_length=12)


class EvaluationReport(StrictModel):
    generated_at: AwareDatetime
    source: Literal["simulation"] = "simulation"
    simulated: Literal[True] = True
    measurement_basis: str = Field(min_length=1, max_length=300)
    scenarios: tuple[FailureScenarioResult, ...] = Field(min_length=1, max_length=20)
    summary: dict[str, int | float]
