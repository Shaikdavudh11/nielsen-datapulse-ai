from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict

from datapulse.core.reliability_config import RuleName
from datapulse.modules.telemetry.public import ReliabilitySnapshot, RuleResult


class RelatedEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: UUID
    result: RuleResult
    snapshot: ReliabilitySnapshot


class RelatedHistory(BaseModel):
    records: list[RelatedEvaluation]
    truncated: bool


Transition = Literal["opened", "correlated", "cleared", "unchanged", "ignored"]


class IncidentView(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True)
    id: UUID
    rule: RuleName
    group: str
    job_id: UUID | None
    severity: Literal["warning", "critical"]
    status: Literal["open", "resolved"]
    opened_at: AwareDatetime
    last_seen_at: AwareDatetime
    resolved_at: AwareDatetime | None


class Decision(BaseModel):
    result: RuleResult
    transition: Transition
    incident_id: UUID | None


class EvaluationReport(BaseModel):
    observed_at: AwareDatetime
    decisions: list[Decision]
