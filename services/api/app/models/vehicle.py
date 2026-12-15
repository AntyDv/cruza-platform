import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Vehicle(Base):
    __tablename__ = "vehicles"

    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "code",
            name="uq_vehicles_tenant_code",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'MAINTENANCE', 'INACTIVE')",
            name="ck_vehicles_status",
        ),
        CheckConstraint(
            "data_class IN ('OBSERVED', 'OFFICIAL_ESTIMATED', "
            "'DERIVED', 'SIMULATED', 'MISSING')",
            name="ck_vehicles_data_class",
        ),
        CheckConstraint(
            "body_volume_m3 IS NULL OR body_volume_m3 > 0",
            name="ck_vehicles_volume",
        ),
        CheckConstraint(
            "payload_capacity_kg IS NULL OR payload_capacity_kg > 0",
            name="ck_vehicles_payload",
        ),
        CheckConstraint(
            "(body_length_m IS NULL OR body_length_m > 0) AND "
            "(body_width_m IS NULL OR body_width_m > 0) AND "
            "(body_height_m IS NULL OR body_height_m > 0)",
            name="ck_vehicles_dimensions",
        ),
        CheckConstraint(
            "valid_until IS NULL OR valid_from IS NULL "
            "OR valid_until >= valid_from",
            name="ck_vehicles_validity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    code: Mapped[str] = mapped_column(
        String(40), nullable=False
    )

    vehicle_type: Mapped[str] = mapped_column(
        String(80), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="INACTIVE",
        server_default=text("'INACTIVE'"),
    )

    body_volume_m3: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True
    )

    payload_capacity_kg: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )

    body_length_m: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True
    )

    body_width_m: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True
    )

    body_height_m: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True
    )

    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("source_registry.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    data_class: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="MISSING",
        server_default=text("'MISSING'"),
    )

    valid_from: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    valid_until: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
