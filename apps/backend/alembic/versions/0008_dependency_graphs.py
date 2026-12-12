"""Immutable catalog dependency graph versions."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "catalog_graph_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("pipeline", sa.String(64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("document", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("pipeline", "version", name="uq_catalog_graph_version"),
        sa.CheckConstraint("version > 0", name="graph_version_positive"),
    )
    op.execute("""CREATE FUNCTION reject_graph_mutation() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Graph versions are immutable'; END; $$""")
    op.execute("""CREATE TRIGGER graph_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON catalog_graph_versions FOR EACH STATEMENT EXECUTE FUNCTION reject_graph_mutation()""")


def downgrade() -> None:
    op.drop_table("catalog_graph_versions")
    op.execute("DROP FUNCTION reject_graph_mutation()")
