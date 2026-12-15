from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "scenario001"
down_revision = "fleet001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "sim_scenarios",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("generator", sa.String(2), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("split", sa.String(24), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("days", sa.SmallInteger(), server_default="150", nullable=False),
        sa.Column(
            "params_json", postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "generator IN ('G1', 'G2')", name="ck_scenarios_generator"
        ),
        sa.CheckConstraint("days = 150", name="ck_scenarios_days"),
        sa.CheckConstraint(
            "split IN ('FULL_150', 'ROBUSTNESS_150')",
            name="ck_scenarios_split"
        ),
    )
    op.create_index(
        "ix_sim_scenarios_tenant_id", "sim_scenarios", ["tenant_id"]
    )

    op.create_table(
        "demand_truth",
        sa.Column("scenario_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("point_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("kg_true", sa.Numeric(12, 2), nullable=False),
        sa.Column(
            "is_synthetic", sa.Boolean(),
            server_default=sa.text("true"), nullable=False
        ),
        sa.PrimaryKeyConstraint("scenario_id", "point_id", "date"),
        sa.ForeignKeyConstraint(
            ["scenario_id"], ["sim_scenarios.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["point_id"], ["collection_points.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "kg_true >= 0", name="ck_demand_truth_nonnegative"
        ),
    )
    op.create_index(
        "ix_demand_truth_tenant_date",
        "demand_truth", ["tenant_id", "date"]
    )

    op.create_table(
        "collection_observations",
        sa.Column("scenario_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("point_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column(
            "visited", sa.Boolean(),
            server_default=sa.text("false"), nullable=False
        ),
        sa.Column("fill_level_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column(
            "censored", sa.Boolean(),
            server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "is_synthetic", sa.Boolean(),
            server_default=sa.text("true"), nullable=False
        ),
        sa.PrimaryKeyConstraint("scenario_id", "point_id", "date"),
        sa.ForeignKeyConstraint(
            ["scenario_id"], ["sim_scenarios.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["point_id"], ["collection_points.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "fill_level_pct IS NULL OR fill_level_pct BETWEEN 0 AND 100",
            name="ck_observations_fill"
        ),
    )
    op.create_index(
        "ix_observations_tenant_date",
        "collection_observations", ["tenant_id", "date"]
    )


def downgrade():
    op.drop_table("collection_observations")
    op.drop_table("demand_truth")
    op.drop_table("sim_scenarios")