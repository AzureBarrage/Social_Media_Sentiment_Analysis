"""postgres tsvector and indexes

Revision ID: 20260213_0002
Revises: 20260213_0001
Create Date: 2026-02-13 00:10:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260213_0002"
down_revision = "20260213_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(
        sa.text(
            "ALTER TABLE posts "
            "ALTER COLUMN text_tsv TYPE tsvector "
            "USING to_tsvector('english', coalesce(text, ''))"
        )
    )

    op.execute(sa.text("CREATE INDEX IF NOT EXISTS ix_posts_text_tsv_gin ON posts USING GIN (text_tsv)"))
    op.execute(sa.text("CREATE INDEX IF NOT EXISTS ix_posts_query_btree ON posts (query)"))

    op.execute(
        sa.text(
            "CREATE OR REPLACE FUNCTION posts_tsvector_trigger() RETURNS trigger AS $$ "
            "begin "
            "new.text_tsv := to_tsvector('english', coalesce(new.text, '')); "
            "return new; "
            "end "
            "$$ LANGUAGE plpgsql"
        )
    )

    op.execute(
        sa.text(
            "DROP TRIGGER IF EXISTS tsvectorupdate ON posts; "
            "CREATE TRIGGER tsvectorupdate BEFORE INSERT OR UPDATE ON posts "
            "FOR EACH ROW EXECUTE FUNCTION posts_tsvector_trigger()"
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(sa.text("DROP TRIGGER IF EXISTS tsvectorupdate ON posts"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS posts_tsvector_trigger()"))
    op.execute(sa.text("DROP INDEX IF EXISTS ix_posts_text_tsv_gin"))
    op.execute(sa.text("DROP INDEX IF EXISTS ix_posts_query_btree"))

