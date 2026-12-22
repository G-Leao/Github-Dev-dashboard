"""metas do usuário

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "profile_id", sa.Integer(), sa.ForeignKey("github_profiles.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("metric", sa.String(32), nullable=False),
        sa.Column("period", sa.String(8), nullable=True),
        sa.Column("target", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "profile_id", "metric", "period", name="uq_goal_unique"),
    )
    op.create_index("ix_goals_user_id", "goals", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_goals_user_id", table_name="goals")
    op.drop_table("goals")
