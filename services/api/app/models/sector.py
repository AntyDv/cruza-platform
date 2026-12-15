import uuid
from typing import Any

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geometry

from app.core.database import Base


class Sector(Base):
    __tablename__ = "sectors"

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "name",
            name="uq_sectors_tenant_name",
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

    name: Mapped[str] = mapped_column(String(120), nullable=False)

    geom: Mapped[Any] = mapped_column(
        Geometry("GEOMETRY", srid=4326, spatial_index=True),
        nullable=False,
    )

    tenant: Mapped["Tenant"] = relationship(
        back_populates="sectors"
    )

    collection_points: Mapped[list["CollectionPoint"]] = relationship(
        back_populates="sector",
        cascade="all, delete-orphan",
    )
