"""Durable redacted delivery evidence for reliability detection."""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("telemetry_receipts", sa.Column("stored_at", sa.DateTime(timezone=True)))
    op.create_table(
        "telemetry_deliveries",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("topic", sa.String(249), nullable=False),
        sa.Column("partition", sa.Integer(), nullable=False),
        sa.Column("offset", sa.BigInteger(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("payload_sha256", sa.String(64), nullable=False),
        sa.Column("source_id", sa.String(64)),
        sa.Column("event_id", sa.Uuid()),
        sa.UniqueConstraint("topic", "partition", "offset", name="uq_delivery_coordinate"),
        sa.CheckConstraint(
            "outcome IN ('processed','schema_drift','invalid_message','event_conflict')",
            name="delivery_outcome",
        ),
    )
    op.create_index("ix_delivery_window", "telemetry_deliveries", ["topic", "observed_at"])
    op.create_index("ix_delivery_identity", "telemetry_deliveries", ["source_id", "event_id", "id"])
    op.execute("""CREATE FUNCTION reject_delivery_mutation() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Delivery evidence is append-only'; END; $$""")
    op.execute("""CREATE TRIGGER delivery_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON telemetry_deliveries FOR EACH STATEMENT EXECUTE FUNCTION reject_delivery_mutation()""")


def downgrade() -> None:
    op.drop_table("telemetry_deliveries")
    op.execute("DROP FUNCTION reject_delivery_mutation()")
    op.drop_column("telemetry_receipts", "stored_at")
