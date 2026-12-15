import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey,
    Index, Integer, Numeric, SmallInteger, String, func, text
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SimScenario(Base):
    __tablename__ = "sim_scenarios"

    __table_args__ = (
        CheckConstraint("generator IN ('G1', 'G2')", name="ck_scenarios_generator"),
        CheckConstraint("days = 150", name="ck_scenarios_days"),
        CheckConstraint(
            "split IN ('FULL_150', 'ROBUSTNESS_150')",
            name="ck_scenarios_split",
        ),
        Index("ix_sim_scenarios_tenant_id", "tenant_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    generator: Mapped[str] = mapped_column(String(2), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    split: Mapped[str] = mapped_column(String(24), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    days: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=150, server_default=text("150")
    )
    params_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict,
        server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DemandTruth(Base):
    __tablename__ = "demand_truth"

    __table_args__ = (
        CheckConstraint("kg_true >= 0", name="ck_demand_truth_nonnegative"),
        Index("ix_demand_truth_tenant_date", "tenant_id", "date"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sim_scenarios.id", ondelete="CASCADE"),
        primary_key=True,
    )
    point_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("collection_points.id", ondelete="CASCADE"),
        primary_key=True,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    demand_date: Mapped[date] = mapped_column(
        "date", Date, primary_key=True
    )
    kg_true: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class CollectionObservation(Base):
    __tablename__ = "collection_observations"

    __table_args__ = (
        CheckConstraint(
            "fill_level_pct IS NULL OR "
            "fill_level_pct BETWEEN 0 AND 100",
            name="ck_observations_fill",
        ),
        Index("ix_observations_tenant_date", "tenant_id", "date"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sim_scenarios.id", ondelete="CASCADE"),
        primary_key=True,
    )
    point_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("collection_points.id", ondelete="CASCADE"),
        primary_key=True,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    observation_date: Mapped[date] = mapped_column(
        "date", Date, primary_key=True
    )
    visited: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    fill_level_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    censored: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
