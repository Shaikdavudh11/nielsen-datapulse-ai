"""Incident episodes and immutable rule evaluation evidence."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("rule", sa.String(32), nullable=False),
        sa.Column("group", sa.String(80), nullable=False),
        sa.Column("job_id", sa.Uuid()),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('open','resolved')", name="incident_status"),
        sa.CheckConstraint("severity IN ('warning','critical')", name="incident_severity"),
        sa.CheckConstraint(
            "(status='open' AND resolved_at IS NULL) OR "
            "(status='resolved' AND resolved_at IS NOT NULL)",
            name="incident_resolution",
        ),
    )
    op.create_index(
        "uq_incident_open",
        "incidents",
        ["fingerprint"],
        unique=True,
        postgresql_where=sa.text("status='open'"),
    )
    op.create_table(
        "incident_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id")),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("transition", sa.String(16), nullable=False),
        sa.Column("result", JSONB(), nullable=False),
        sa.Column("policy", JSONB(), nullable=False),
        sa.Column("evidence", JSONB(), nullable=False),
        sa.UniqueConstraint("fingerprint", "observed_at", name="uq_incident_evaluation"),
    )
    op.create_index("ix_incident_event_episode", "incident_events", ["incident_id", "observed_at"])
    op.execute("""CREATE FUNCTION reject_incident_event_mutation() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Incident events are append-only'; END; $$""")
    op.execute("""CREATE TRIGGER incident_event_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON incident_events FOR EACH STATEMENT EXECUTE FUNCTION reject_incident_event_mutation()""")


def downgrade() -> None:
    op.drop_table("incident_events")
    op.execute("DROP FUNCTION reject_incident_event_mutation()")
    op.drop_table("incidents")
