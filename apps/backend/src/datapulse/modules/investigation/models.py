from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from datapulse.core.database import Base


class Investigation(Base):
    __tablename__ = "investigations"
    __table_args__ = (
        CheckConstraint("state IN ('running','completed','partial')", name="investigation_state"),
        CheckConstraint("provider IN ('offline','openai')", name="investigation_provider"),
        CheckConstraint(
            "(state='running' AND report IS NULL AND finished_at IS NULL) OR "
            "(state IN ('completed','partial') AND report IS NOT NULL AND finished_at IS NOT NULL)",
            name="investigation_completion",
        ),
        CheckConstraint(
            "finished_at IS NULL OR finished_at >= created_at", name="investigation_time"
        ),
        Index("ix_investigation_incident_created", "incident_id", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    incident_id: Mapped[UUID] = mapped_column(ForeignKey("incidents.id"))
    state: Mapped[str] = mapped_column(String(16))
    question_sha256: Mapped[str] = mapped_column(String(64))
    intent: Mapped[list[str]] = mapped_column(JSONB)
    provider: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    configuration: Mapped[dict[str, Any]] = mapped_column(JSONB)
    report: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
