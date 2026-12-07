"""add a GIN index for policy-clause full-text retrieval

Revision ID: 20261207_fts1
Revises: 1c6a142ee90b
Create Date: 2026-12-07
"""
from alembic import op

revision = "20261207_fts1"
down_revision = "1c6a142ee90b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("""
            CREATE INDEX IF NOT EXISTS ix_policy_clauses_search_gin
            ON policy_clauses USING GIN (
                to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(body, ''))
            )
        """)


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_policy_clauses_search_gin")
