"""Append-only audit events; no speculative identity or pipeline tables."""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("action ~ '^[a-z][a-z0-9_.]*$'", name="action_format"),
        sa.CheckConstraint("resource_type ~ '^[a-z][a-z0-9_]*$'", name="resource_format"),
    )
    op.create_index("ix_audit_logs_resource_time", "audit_logs", ["resource_id", "occurred_at"])
    op.create_index("ix_audit_logs_request_id", "audit_logs", ["request_id"])
    op.execute("""CREATE FUNCTION reject_audit_mutation() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN
    RAISE EXCEPTION 'Audit records are append-only'; END; $$""")
    op.execute("""CREATE TRIGGER audit_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON audit_logs FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_mutation()""")


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.execute("DROP FUNCTION reject_audit_mutation()")
