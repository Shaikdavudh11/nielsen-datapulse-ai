from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from datapulse.core.database import Base


class ProcessingJob(Base):
    __tablename__ = "telemetry_processing_jobs"
    __table_args__ = (
        CheckConstraint(
            "state IN ('pending','running','completed','failed','retrying')", name="job_state"
        ),
        CheckConstraint("attempt >= 0 AND attempt <= 3", name="job_attempt"),
        Index("ix_telemetry_jobs_schedule", "state", "available_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    manifest: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    attempt: Mapped[int] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token: Mapped[UUID | None] = mapped_column()
    output_key: Mapped[str | None] = mapped_column(String(256))
    output_digest: Mapped[str | None] = mapped_column(String(64))


class JobHistory(Base):
    __tablename__ = "telemetry_job_history"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    job_id: Mapped[UUID] = mapped_column(ForeignKey("telemetry_processing_jobs.id"), index=True)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    attempt: Mapped[int] = mapped_column(nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64))
