from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from datapulse.core.database import Base


class RemediationActionRecord(Base):
    __tablename__ = "remediation_actions"
    __table_args__ = (
        CheckConstraint(
            "action IN ('restart_workload','retry_processing_job','scale_workload',"
            "'reprocess_records','notify_operators')",
            name="remediation_action_kind",
        ),
        CheckConstraint(
            "state IN ('proposed','approved','rejected','succeeded','failed',"
            "'verification_failed')",
            name="remediation_action_state",
        ),
        CheckConstraint("expires_at > created_at", name="remediation_expiry"),
        CheckConstraint(
            "(state IN ('proposed','rejected') AND approved_by IS NULL AND approved_at IS NULL) OR "
            "(state NOT IN ('proposed','rejected') AND approved_by IS NOT NULL "
            "AND approved_at IS NOT NULL) OR action='notify_operators'",
            name="remediation_approval_consistency",
        ),
        Index("ix_remediation_incident_created", "incident_id", "created_at"),
        Index("ix_remediation_state_expiry", "state", "expires_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    incident_id: Mapped[UUID] = mapped_column(ForeignKey("incidents.id"), nullable=False)
    investigation_id: Mapped[UUID | None] = mapped_column(ForeignKey("investigations.id"))
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    target: Mapped[str] = mapped_column(String(80), nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    created_by: Mapped[UUID] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    policy: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    policy_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_by: Mapped[UUID | None] = mapped_column()
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approval_reason: Mapped[str | None] = mapped_column(String(240))
    execution: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    verification: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    recovery_procedure: Mapped[str | None] = mapped_column(String(240))


class RemediationActionEvent(Base):
    __tablename__ = "remediation_action_events"
    __table_args__ = (
        CheckConstraint(
            "transition IN ('proposed','approved','rejected','execution_started',"
            "'execution_failed','verification_succeeded','verification_failed')",
            name="remediation_event_transition",
        ),
        Index("ix_remediation_events_action_time", "action_id", "occurred_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    action_id: Mapped[UUID] = mapped_column(
        ForeignKey("remediation_actions.id"), nullable=False, index=True
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    transition: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[UUID] = mapped_column(nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
