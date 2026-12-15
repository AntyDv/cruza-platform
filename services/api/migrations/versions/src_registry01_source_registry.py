from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "src_registry01"
down_revision = "2480dc2b29b6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "source_registry",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("publisher", sa.String(180), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column(
            "date_downloaded",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("period", sa.String(80), nullable=True),
        sa.Column("license", sa.String(160), nullable=True),
        sa.Column("checksum", sa.String(64), nullable=True),
        sa.Column(
            "status",
            sa.String(24),
            server_default=sa.text("'PENDING_REVIEW'"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "status IN ('PENDING_REVIEW', 'VERIFIED', 'REJECTED')",
            name="ck_source_registry_status",
        ),
        sa.CheckConstraint(
            "checksum IS NULL OR checksum ~ '^[0-9a-fA-F]{64}$'",
            name="ck_source_registry_checksum",
        ),
    )


def downgrade():
    op.drop_table("source_registry")