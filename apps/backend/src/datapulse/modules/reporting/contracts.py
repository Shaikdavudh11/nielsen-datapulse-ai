from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

Currency = Literal["USD"]
CostSource = Literal["simulation", "aws_cur", "aws_cost_explorer"]
ReportKind = Literal[
    "pipeline_health",
    "data_freshness",
    "data_quality",
    "incident_timeline",
    "root_cause",
    "remediation",
    "recovery_verification",
    "cost_optimization",
]
ReportFormat = Literal["json", "markdown"]
Severity = Literal["info", "warning", "critical"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class TimeWindow(StrictModel):
    start: AwareDatetime
    end: AwareDatetime

    @field_validator("start", "end", mode="after")
    @classmethod
    def utc_required(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def bounded_window(self) -> Self:
        if self.end <= self.start:
            raise ValueError("Report window end must be after start")
        if (self.end - self.start).total_seconds() > 60 * 60 * 24 * 31:
            raise ValueError("Report window cannot exceed 31 days")
        return self


class CostResource(StrictModel):
    resource_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_.:/-]+$")
    resource_type: Literal["compute", "storage", "network", "database", "observability"]
    workload: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9][a-z0-9_.:-]*$")
    environment: Literal["local", "demo", "staging", "production"]
    hourly_cost: Decimal = Field(ge=0, max_digits=12, decimal_places=6)
    utilisation_percent: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=2)
    storage_gib: Decimal | None = Field(default=None, ge=0, decimal_places=3)
    storage_growth_gib: Decimal | None = Field(default=None, ge=0, decimal_places=3)
    requests: int | None = Field(default=None, ge=0)
    tags: dict[str, str] = Field(default_factory=dict, max_length=12)


class CostSnapshot(StrictModel):
    window: TimeWindow
    source: CostSource
    currency: Currency = "USD"
    actual_bill: bool = False
    resources: tuple[CostResource, ...] = Field(max_length=200)
    generated_at: AwareDatetime

    @model_validator(mode="after")
    def simulated_data_is_not_a_bill(self) -> Self:
        if self.source == "simulation" and self.actual_bill:
            raise ValueError("Simulated cost data must not be marked as an actual bill")
        return self


class CostFinding(StrictModel):
    category: Literal[
        "idle_resource",
        "storage_growth",
        "expensive_workload",
        "unexpected_consumption",
        "utilisation",
    ]
    severity: Severity
    resource_id: str
    workload: str
    estimated_cost: Decimal = Field(ge=0, max_digits=12, decimal_places=6)
    detail: str = Field(min_length=1, max_length=280)
    recommendation: str = Field(min_length=1, max_length=280)


class ReportSection(StrictModel):
    title: str = Field(min_length=1, max_length=80)
    findings: tuple[str, ...] = Field(default_factory=tuple, max_length=50)
    metrics: dict[str, int | float | str | bool | None] = Field(default_factory=dict)
    limitations: tuple[str, ...] = Field(default_factory=tuple, max_length=20)


class ReportDocument(StrictModel):
    report_id: UUID
    kind: ReportKind
    title: str = Field(min_length=1, max_length=120)
    generated_at: AwareDatetime
    window: TimeWindow | None = None
    source: Literal["observed", "simulation", "mixed"]
    simulated: bool
    summary: str = Field(min_length=1, max_length=500)
    sections: tuple[ReportSection, ...] = Field(max_length=16)
    exportable_formats: tuple[ReportFormat, ...] = ("json", "markdown")

    @model_validator(mode="after")
    def simulation_disclosure(self) -> Self:
        if self.simulated and "simulat" not in self.summary.lower():
            raise ValueError("Simulated reports must disclose simulation in the summary")
        return self


class ReportBundle(StrictModel):
    generated_at: AwareDatetime
    reports: tuple[ReportDocument, ...] = Field(min_length=1, max_length=12)
    limitations: tuple[str, ...] = Field(default_factory=tuple, max_length=20)
