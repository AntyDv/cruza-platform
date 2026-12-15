from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "fleet001"
down_revision = "src_registry01"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "vehicles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("vehicle_type", sa.String(80), nullable=False),
        sa.Column("status", sa.String(20),
                  server_default=sa.text("'INACTIVE'"), nullable=False),
        sa.Column("body_volume_m3", sa.Numeric(10, 2), nullable=True),
        sa.Column("payload_capacity_kg", sa.Numeric(12, 2), nullable=True),
        sa.Column("body_length_m", sa.Numeric(8, 2), nullable=True),
        sa.Column("body_width_m", sa.Numeric(8, 2), nullable=True),
        sa.Column("body_height_m", sa.Numeric(8, 2), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("data_class", sa.String(24),
                  server_default=sa.text("'MISSING'"), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),

        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "code",
                            name="uq_vehicles_tenant_code"),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["source_registry.id"], ondelete="SET NULL"
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'MAINTENANCE', 'INACTIVE')",
            name="ck_vehicles_status",
        ),
        sa.CheckConstraint(
            "data_class IN ('OBSERVED', 'OFFICIAL_ESTIMATED', "
            "'DERIVED', 'SIMULATED', 'MISSING')",
            name="ck_vehicles_data_class",
        ),
        sa.CheckConstraint(
            "body_volume_m3 IS NULL OR body_volume_m3 > 0",
            name="ck_vehicles_volume",
        ),
        sa.CheckConstraint(
            "payload_capacity_kg IS NULL OR payload_capacity_kg > 0",
            name="ck_vehicles_payload",
        ),
        sa.CheckConstraint(
            "(body_length_m IS NULL OR body_length_m > 0) AND "
            "(body_width_m IS NULL OR body_width_m > 0) AND "
            "(body_height_m IS NULL OR body_height_m > 0)",
            name="ck_vehicles_dimensions",
        ),
        sa.CheckConstraint(
            "valid_until IS NULL OR valid_from IS NULL "
            "OR valid_until >= valid_from",
            name="ck_vehicles_validity",
        ),
    )

    op.create_index("ix_vehicles_tenant_id", "vehicles", ["tenant_id"])
    op.create_index("ix_vehicles_source_id", "vehicles", ["source_id"])


def downgrade():
    op.drop_table("vehicles")