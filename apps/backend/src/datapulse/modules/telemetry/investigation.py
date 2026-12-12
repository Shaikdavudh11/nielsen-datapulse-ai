"""Safe ETL read contract owned by telemetry, without artifact keys or exception text."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from datapulse.core.database import Database
from datapulse.modules.telemetry.jobs import JobRepository

JobState = Literal["pending", "running", "completed", "failed", "retrying"]
FailureCode = Literal[
    "incomplete_input",
    "duplicate_input",
    "invalid_artifact",
    "digest_mismatch",
    "dependency_failure",
    "lease_expired",
    "other",
]
CODES = {
    "incomplete_input",
    "duplicate_input",
    "invalid_artifact",
    "digest_mismatch",
    "dependency_failure",
    "lease_expired",
}


class AttemptEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    state: JobState
    attempt: int = Field(ge=0, le=3)
    at: AwareDatetime
    code: FailureCode | None


class JobEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    job_id: UUID
    state: JobState
    attempt: int = Field(ge=0, le=3)
    history: list[AttemptEvidence] = Field(max_length=12)


def job_evidence(database: Database, job_id: UUID) -> JobEvidence:
    record = JobRepository(database).inspect(job_id)
    return JobEvidence.model_validate(
        dict(
            job_id=job_id,
            state=record["state"],
            attempt=record["attempt"],
            history=[
                dict(
                    state=h["state"],
                    attempt=h["attempt"],
                    at=h["at"],
                    code=h["code"] if h["code"] in CODES or h["code"] is None else "other",
                )
                for h in record["history"][-12:]
            ],
        )
    )
