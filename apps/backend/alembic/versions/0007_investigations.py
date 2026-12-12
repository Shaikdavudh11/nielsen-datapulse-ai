"""Investigation history with immutable finalized reports and fixed run scope."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "investigations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id"), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("question_sha256", sa.String(64), nullable=False),
        sa.Column("intent", JSONB(), nullable=False),
        sa.Column("provider", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("configuration", JSONB(), nullable=False),
        sa.Column("report", JSONB(none_as_null=True)),
        sa.CheckConstraint(
            "state IN ('running','completed','partial')", name="investigation_state"
        ),
        sa.CheckConstraint("provider IN ('offline','openai')", name="investigation_provider"),
        sa.CheckConstraint(
            "(state='running' AND report IS NULL AND finished_at IS NULL) OR "
            "(state IN ('completed','partial') AND report IS NOT NULL AND finished_at IS NOT NULL)",
            name="investigation_completion",
        ),
        sa.CheckConstraint(
            "finished_at IS NULL OR finished_at >= created_at", name="investigation_time"
        ),
    )
    op.create_index(
        "ix_investigation_incident_created", "investigations", ["incident_id", "created_at"]
    )
    op.execute("""CREATE FUNCTION guard_investigation_history() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN
      IF TG_OP <> 'UPDATE' THEN RAISE EXCEPTION 'Investigation history cannot be removed'; END IF;
      IF OLD.state <> 'running' OR NEW.state NOT IN ('completed','partial')
         OR NEW.id IS DISTINCT FROM OLD.id OR NEW.incident_id IS DISTINCT FROM OLD.incident_id
         OR NEW.question_sha256 IS DISTINCT FROM OLD.question_sha256
         OR NEW.intent IS DISTINCT FROM OLD.intent OR NEW.provider IS DISTINCT FROM OLD.provider
         OR NEW.configuration IS DISTINCT FROM OLD.configuration
         OR NEW.created_at IS DISTINCT FROM OLD.created_at
      THEN RAISE EXCEPTION 'Investigation scope and finalized history are immutable'; END IF;
      RETURN NEW;
    END; $$""")
    op.execute("""CREATE TRIGGER investigation_immutable BEFORE UPDATE OR DELETE
    ON investigations FOR EACH ROW EXECUTE FUNCTION guard_investigation_history()""")
    op.execute("""CREATE TRIGGER investigation_no_truncate BEFORE TRUNCATE
    ON investigations FOR EACH STATEMENT EXECUTE FUNCTION guard_investigation_history()""")


def downgrade() -> None:
    op.drop_table("investigations")
    op.execute("DROP FUNCTION guard_investigation_history()")
