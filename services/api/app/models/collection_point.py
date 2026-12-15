import uuid
from typing import Any
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geometry

from app.core.database import Base


class CollectionPoint(Base):
    __tablename__ = "collection_points"

    __table_args__ = (
        CheckConstraint(
            "base_kg >= 0",
            name="ck_collection_points_base_kg",
        ),
        CheckConstraint(
            "container_capacity_kg IS NULL OR container_capacity_kg >= 0",
            name="ck_collection_points_capacity",
        ),
        CheckConstraint(
            "intra_dist_m >= 0 AND intra_time_s >= 0",
            name="ck_collection_points_intra",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    sector_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sectors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    node_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    location: Mapped[Any] = mapped_column(
        Geometry("POINT", srid=4326, spatial_index=True),
        nullable=False,
    )

    catchment_geom: Mapped[Any | None] = mapped_column(
        Geometry("GEOMETRY", srid=4326, spatial_index=True),
        nullable=True,
    )

    base_kg: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    container_capacity_kg: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )

    service_days: Mapped[list[int]] = mapped_column(
        ARRAY(SmallInteger),
        nullable=False,
        default=list,
        server_default=text("ARRAY[]::smallint[]"),
    )

    intra_dist_m: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )

    intra_time_s: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )

    is_synthetic: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    sector: Mapped["Sector"] = relationship(
        back_populates="collection_points"
    )
