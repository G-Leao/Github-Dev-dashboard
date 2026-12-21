"""login via Supabase: external_id e github_id opcional

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("external_id", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_users_external_id", "users", ["external_id"])
    op.alter_column("users", "github_id", existing_type=sa.BigInteger(), nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM users WHERE github_id IS NULL")
    op.alter_column("users", "github_id", existing_type=sa.BigInteger(), nullable=False)
    op.drop_constraint("uq_users_external_id", "users", type_="unique")
    op.drop_column("users", "external_id")
