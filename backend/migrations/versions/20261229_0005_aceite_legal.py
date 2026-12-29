"""registro de aceite dos textos legais

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Colunas anuláveis: contas existentes e login com GitHub seguem funcionando
    # e podem registrar o aceite da versão vigente na tela Conta.
    op.add_column("users", sa.Column("legal_accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("legal_version", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "legal_version")
    op.drop_column("users", "legal_accepted_at")
