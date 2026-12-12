"""Durable ETL jobs and append-only execution history."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "telemetry_processing_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("manifest", JSONB(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("token", sa.Uuid()),
        sa.Column("output_key", sa.String(256)),
        sa.Column("output_digest", sa.String(64)),
        sa.CheckConstraint(
            "state IN ('pending','running','completed','failed','retrying')", name="job_state"
        ),
        sa.CheckConstraint("attempt >= 0 AND attempt <= 3", name="job_attempt"),
    )
    op.create_index(
        "ix_telemetry_jobs_schedule", "telemetry_processing_jobs", ["state", "available_at"]
    )
    op.create_table(
        "telemetry_job_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "job_id", sa.Uuid(), sa.ForeignKey("telemetry_processing_jobs.id"), nullable=False
        ),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("code", sa.String(64)),
    )
    op.create_index("ix_telemetry_job_history_job_id", "telemetry_job_history", ["job_id"])
    op.execute("""CREATE FUNCTION reject_job_history_mutation() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Job history is append-only'; END; $$""")
    op.execute("""CREATE TRIGGER job_history_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON telemetry_job_history FOR EACH STATEMENT EXECUTE FUNCTION reject_job_history_mutation()""")


def downgrade() -> None:
    op.drop_table("telemetry_job_history")
    op.execute("DROP FUNCTION reject_job_history_mutation()")
    op.drop_table("telemetry_processing_jobs")
