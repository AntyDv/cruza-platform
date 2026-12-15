import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CensusBlockPopulation(Base):
    __tablename__ = "census_block_population"

    __table_args__ = (
        CheckConstraint(
            "population_factor_sum >= 0",
            name="ck_census_population_nonnegative",
        ),
        CheckConstraint(
            "census_year BETWEEN 1900 AND 2100",
            name="ck_census_population_year",
        ),
        UniqueConstraint(
            "tenant_id",
            "census_year",
            "manzana_id",
            name="uq_census_block_population_tenant_year_manzana",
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

    ubigeo: Mapped[str] = mapped_column(
        String(6), nullable=False, index=True
    )

    district_name: Mapped[str] = mapped_column(
        String(120), nullable=False
    )

    census_year: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=2017
    )

    redatam_district_code: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    manzana_id: Mapped[str] = mapped_column(
        String(40), nullable=False
    )

    manzana_number: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    population_factor_sum: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False
    )

    source_code: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="SRC-09",
        server_default=text("'SRC-09'"),
    )

    population_measure: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    spatial_status: Mapped[str] = mapped_column(
        String(40), nullable=False
    )

    redatam_manzana_label: Mapped[str | None] = mapped_column(
        String(254), nullable=True
    )

    imported_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
