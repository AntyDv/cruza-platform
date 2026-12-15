import uuid
from typing import Any

from sqlalchemy import String, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geometry

from app.core.database import Base


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    ubigeo: Mapped[str] = mapped_column(
        String(6), nullable=False, unique=True
    )
    boundary: Mapped[Any | None] = mapped_column(
        Geometry("GEOMETRY", srid=4326, spatial_index=True),
        nullable=True,
    )
    config_json: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    sectors: Mapped[list["Sector"]] = relationship(
        back_populates="tenant",
        cascade="all, delete-orphan",
    )

    facilities: Mapped[list["Facility"]] = relationship(
        back_populates="tenant",
    )
