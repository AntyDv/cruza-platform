"""Preserve the original lifetime of withdrawn municipal notices."""

import sqlalchemy as sa
from alembic import op

revision = "notices002"
down_revision = "operations001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "public_notices",
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade():
    raise RuntimeError("La retirada de avisos se conserva para auditoría.")
