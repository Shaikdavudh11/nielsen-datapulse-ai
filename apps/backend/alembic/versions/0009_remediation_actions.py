"""Approval-controlled remediation actions."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "remediation_actions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("incident_id", sa.Uuid(), nullable=False),
        sa.Column("investigation_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("target", sa.String(80), nullable=False),
        sa.Column("parameters", JSONB(), nullable=False),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("policy", JSONB(), nullable=False),
        sa.Column("policy_digest", sa.String(64), nullable=False),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approval_reason", sa.String(240), nullable=True),
        sa.Column("execution", JSONB(none_as_null=True), nullable=True),
        sa.Column("verification", JSONB(none_as_null=True), nullable=True),
        sa.Column("recovery_procedure", sa.String(240), nullable=True),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"]),
        sa.ForeignKeyConstraint(["investigation_id"], ["investigations.id"]),
        sa.CheckConstraint(
            "action IN ('restart_workload','retry_processing_job','scale_workload',"
            "'reprocess_records','notify_operators')",
            name="remediation_action_kind",
        ),
        sa.CheckConstraint(
            "state IN ('proposed','approved','rejected','succeeded','failed',"
            "'verification_failed')",
            name="remediation_action_state",
        ),
        sa.CheckConstraint("expires_at > created_at", name="remediation_expiry"),
        sa.CheckConstraint(
            "(state IN ('proposed','rejected') AND approved_by IS NULL AND approved_at IS NULL) OR "
            "(state NOT IN ('proposed','rejected') AND approved_by IS NOT NULL "
            "AND approved_at IS NOT NULL) OR action='notify_operators'",
            name="remediation_approval_consistency",
        ),
    )
    op.create_index(
        "ix_remediation_incident_created",
        "remediation_actions",
        ["incident_id", "created_at"],
    )
    op.create_index("ix_remediation_state_expiry", "remediation_actions", ["state", "expires_at"])
    op.create_table(
        "remediation_action_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("action_id", sa.Uuid(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("transition", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("details", JSONB(), nullable=False),
        sa.ForeignKeyConstraint(["action_id"], ["remediation_actions.id"]),
        sa.CheckConstraint(
            "transition IN ('proposed','approved','rejected','execution_started',"
            "'execution_failed','verification_succeeded','verification_failed')",
            name="remediation_event_transition",
        ),
    )
    op.create_index(
        "ix_remediation_action_events_action_id", "remediation_action_events", ["action_id"]
    )
    op.create_index(
        "ix_remediation_events_action_time",
        "remediation_action_events",
        ["action_id", "occurred_at"],
    )
    op.execute("""CREATE FUNCTION reject_remediation_event_mutation() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Remediation events are append-only'; END; $$""")
    op.execute("""CREATE TRIGGER remediation_events_append_only BEFORE UPDATE OR DELETE OR TRUNCATE
    ON remediation_action_events FOR EACH STATEMENT
    EXECUTE FUNCTION reject_remediation_event_mutation()""")


def downgrade() -> None:
    op.drop_table("remediation_action_events")
    op.drop_table("remediation_actions")
    op.execute("DROP FUNCTION reject_remediation_event_mutation()")
