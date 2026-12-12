"""Payload-free ingestion evidence; coordinates are the durable replay boundary."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from datapulse.core.database import Base


class DeliveryEvidence(Base):
    __tablename__ = "telemetry_deliveries"
    __table_args__ = (
        UniqueConstraint("topic", "partition", "offset", name="uq_delivery_coordinate"),
        CheckConstraint(
            "outcome IN ('processed','schema_drift','invalid_message','event_conflict')",
            name="delivery_outcome",
        ),
        Index("ix_delivery_window", "topic", "observed_at"),
        Index("ix_delivery_identity", "source_id", "event_id", "id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    topic: Mapped[str] = mapped_column(String(249))
    partition: Mapped[int]
    offset: Mapped[int] = mapped_column(BigInteger)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str] = mapped_column(String(32))
    payload_sha256: Mapped[str] = mapped_column(String(64))
    source_id: Mapped[str | None] = mapped_column(String(64))
    event_id: Mapped[UUID | None]
