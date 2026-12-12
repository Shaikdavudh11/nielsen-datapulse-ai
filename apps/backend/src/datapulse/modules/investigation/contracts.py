import json
from hashlib import sha256
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from datapulse.modules.investigation.root_cause import RootCauseAnalysis
from datapulse.modules.telemetry.public import JobEvidence, ReliabilitySnapshot, RuleResult

Capability = Literal["pipeline", "kafka", "etl", "kubernetes"]
TOOL_NAMES = ("pipeline", "kafka", "etl", "kubernetes")
HypothesisCode = Literal["processing_backlog", "input_arrival_gap", "workload_instability"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class WorkloadEvidence(StrictModel):
    workload: Literal[
        "api",
        "consumer",
        "frontend",
        "postgres",
        "redpanda",
        "minio",
        "prometheus",
        "loki",
        "grafana",
    ]
    pods: int = Field(ge=1, le=30, strict=True)
    ready: int = Field(ge=0, le=30, strict=True)
    restarts: int = Field(ge=0, le=1000000, strict=True)
    reasons: list[
        Literal[
            "CrashLoopBackOff",
            "ImagePullBackOff",
            "ErrImagePull",
            "OOMKilled",
            "Error",
            "Completed",
            "other",
        ]
    ] = Field(max_length=7)

    @model_validator(mode="after")
    def readiness_bound(self) -> Self:
        if self.ready > self.pods:
            raise ValueError("Ready count exceeds observed pods")
        return self


class EvidenceData(StrictModel):
    result: RuleResult | None = None
    snapshot: ReliabilitySnapshot | None = None
    job: JobEvidence | None = None
    workloads: list[WorkloadEvidence] = Field(default_factory=list, max_length=9)


class Evidence(StrictModel):
    id: str
    digest: str
    source: Literal["incident", "pipeline", "kafka", "etl", "kubernetes"]
    observed_at: AwareDatetime | None
    collected_at: AwareDatetime
    status: Literal["available", "historical", "stale", "unavailable"]
    reason: Literal[
        "collected", "not_configured", "not_available", "no_job", "stale", "budget_exhausted"
    ]
    data: EvidenceData

    @classmethod
    def create(cls, **values: Any) -> "Evidence":
        # Hash the complete sanitized snapshot, never a model-supplied citation.
        encoded = json.dumps(
            values,
            sort_keys=True,
            default=lambda v: (
                v.model_dump(mode="json") if isinstance(v, BaseModel) else v.isoformat()
            ),
            separators=(",", ":"),
        )
        digest = sha256(encoded.encode()).hexdigest()
        return cls(id="e-" + digest[:20], digest=digest, **values)


class Finding(StrictModel):
    id: str
    capability: Literal["incident", "pipeline", "kafka", "etl", "kubernetes"]
    text: str
    evidence_id: str
    field: str
    historical: bool = False


class Hypothesis(StrictModel):
    code: HypothesisCode
    status: Literal["unverified"] = "unverified"
    text: str
    evidence_ids: list[str]


class ToolCall(StrictModel):
    name: Capability
    arguments: dict[str, Any] = Field(default_factory=dict)


class Selection(StrictModel):
    prioritized_finding_ids: list[str] = Field(max_length=32)
    hypothesis_codes: list[HypothesisCode] = Field(max_length=3)


class ProviderTurn(StrictModel):
    calls: list[ToolCall] = Field(default_factory=list, max_length=4)
    selection: Selection | None = None
    input_tokens: int = Field(default=0, ge=0, strict=True)
    output_tokens: int = Field(default=0, ge=0, strict=True)

    @model_validator(mode="after")
    def one_action(self) -> Self:
        if bool(self.calls) == (self.selection is not None):
            raise ValueError("Return tool requests or a final selection")
        return self


class InvestigationReport(StrictModel):
    investigation_id: UUID
    incident_id: UUID
    intent: list[Capability]
    state: Literal["completed", "partial"]
    mode: Literal["offline", "model_assisted", "fallback"]
    model: str | None
    prompt_version: Literal[1] = 1
    redaction_version: Literal[1] = 1
    root_cause: Literal["undetermined", "probable"] = "undetermined"
    analysis: RootCauseAnalysis | None = None
    evidence: list[Evidence]
    findings: list[Finding]
    prioritized_finding_ids: list[str]
    hypotheses: list[Hypothesis]
    limitations: list[str]
    tool_trace: list[Capability]
    input_tokens: int
    output_tokens: int
    usage_complete: bool

    @model_validator(mode="after")
    def grounded_assessment(self) -> Self:
        if self.root_cause != (self.analysis.assessment if self.analysis else "undetermined"):
            raise ValueError("Root cause assessment must agree with the evidence analysis")
        return self


class InvestigationRun(StrictModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    id: UUID
    incident_id: UUID
    state: Literal["running", "completed", "partial"]
    question_sha256: str
    intent: list[Capability]
    provider: Literal["offline", "openai"]
    created_at: AwareDatetime
    finished_at: AwareDatetime | None
    configuration: dict[str, Any]
    report: InvestigationReport | None
