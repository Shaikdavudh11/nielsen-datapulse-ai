from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from datapulse.core.database import Base


class Receipt(Base):
    __tablename__ = "telemetry_receipts"
    __table_args__ = (CheckConstraint("state IN ('pending', 'stored')", name="receipt_state"),)
    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    processing_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    stored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    object_key: Mapped[str] = mapped_column(String(256), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)


class ConsumerState(Base):
    __tablename__ = "telemetry_consumers"
    group_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    assigned_partitions: Mapped[int] = mapped_column(nullable=False)
    lag: Mapped[int | None] = mapped_column(nullable=True)
    processed: Mapped[int] = mapped_column(nullable=False)
    rejected: Mapped[int] = mapped_column(nullable=False)
