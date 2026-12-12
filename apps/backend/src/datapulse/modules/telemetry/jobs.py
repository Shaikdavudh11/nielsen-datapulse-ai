"""Durable, fenced state transitions; all transactions finish before artifact I/O."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from datapulse.core.database import Database
from datapulse.modules.telemetry.etl import DatasetRequest, InputInvalid
from datapulse.modules.telemetry.job_models import JobHistory, ProcessingJob
from datapulse.modules.telemetry.models import Receipt


class JobUnavailable(Exception):
    pass


class JobRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def record(
        session: Session, job: ProcessingJob, now: datetime, code: str | None = None
    ) -> None:
        session.add(
            JobHistory(
                job_id=job.id, state=job.state, attempt=job.attempt, occurred_at=now, code=code
            )
        )

    def submit(self, request: DatasetRequest) -> UUID:
        with self.database.transaction() as session:
            now = session.execute(select(func.clock_timestamp())).scalar_one()
            inserted = session.scalar(
                insert(ProcessingJob)
                .values(
                    id=request.job_id,
                    manifest=request.canonical_manifest(),
                    state="pending",
                    attempt=0,
                    created_at=now,
                    available_at=now,
                )
                .on_conflict_do_nothing()
                .returning(ProcessingJob.id)
            )
            job = session.get(ProcessingJob, request.job_id)
            assert job is not None
            if job.manifest != request.canonical_manifest():
                raise ValueError("Job identity conflicts with its manifest")
            if inserted:
                self.record(session, job, now)
        return request.job_id

    def claim(self, job_id: UUID) -> tuple[DatasetRequest, UUID] | None:
        with self.database.transaction() as session:
            job = session.scalar(
                select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update()
            )
            if job is None:
                raise KeyError("Unknown job")
            now = session.execute(select(func.clock_timestamp())).scalar_one()
            if job.state in {"completed", "failed"}:
                return None
            if job.state == "running":
                if job.lease_until and job.lease_until > now:
                    raise JobUnavailable("Job already claimed")
                job.state = "failed" if job.attempt >= 3 else "retrying"
                if job.state == "failed":
                    job.finished_at = now
                    job.token, job.lease_until = None, None
                self.record(session, job, now, "lease_expired")
                if job.state == "failed":
                    return None
            elif job.available_at > now:
                raise JobUnavailable("Retry is not due")
            job.state = "running"
            job.attempt += 1
            job.token = uuid4()
            job.started_at = now
            job.lease_until = now + timedelta(seconds=120)
            self.record(session, job, now)
            return DatasetRequest.model_validate(
                {"job_id": job.id, "events": job.manifest}
            ), job.token

    def finish(
        self,
        job_id: UUID,
        token: UUID,
        *,
        key: str | None = None,
        digest: str | None = None,
        code: str | None = None,
        permanent: bool = False,
    ) -> None:
        with self.database.transaction() as session:
            job = session.scalar(
                select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update()
            )
            now = session.execute(select(func.clock_timestamp())).scalar_one()
            if (
                job is None
                or job.state != "running"
                or job.token != token
                or job.lease_until is None
                or job.lease_until <= now
            ):
                raise JobUnavailable("Expired or superseded claim")
            if code is None:
                if not key or not digest:
                    raise ValueError("Publication metadata is required")
                job.state, job.output_key, job.output_digest = "completed", key, digest
                job.finished_at = now
            elif permanent or job.attempt >= 3:
                job.state, job.finished_at = "failed", now
            else:
                job.state = "retrying"
                job.available_at = now + timedelta(seconds=2 ** (job.attempt - 1))
            job.lease_until, job.token = None, None
            self.record(session, job, now, code)

    def inputs(self, request: DatasetRequest) -> list[tuple[str, str]]:
        with self.database.transaction() as session:
            rows = list(
                session.scalars(
                    select(Receipt).where(
                        tuple_(Receipt.source_id, Receipt.event_id).in_(
                            [e.identity() for e in request.events]
                        ),
                        Receipt.state == "stored",
                    )
                )
            )
            if len(rows) != len(request.events):
                raise InputInvalid("incomplete_input")
            return [(row.object_key, row.payload_sha256) for row in rows]

    def inspect(self, job_id: UUID) -> dict[str, Any]:
        with self.database.transaction() as session:
            job = session.get(ProcessingJob, job_id)
            if job is None:
                raise KeyError("Unknown job")
            history = session.scalars(
                select(JobHistory).where(JobHistory.job_id == job_id).order_by(JobHistory.id)
            )
            return dict(
                job_id=str(job.id),
                state=job.state,
                attempt=job.attempt,
                created_at=job.created_at.isoformat(),
                started_at=job.started_at.isoformat() if job.started_at else None,
                finished_at=job.finished_at.isoformat() if job.finished_at else None,
                available_at=job.available_at.isoformat(),
                output_key=job.output_key,
                output_digest=job.output_digest,
                history=[
                    dict(
                        state=h.state, attempt=h.attempt, at=h.occurred_at.isoformat(), code=h.code
                    )
                    for h in history
                ],
            )
