import math
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class CollectionPointCreate(BaseModel):
    node_type: str = Field(min_length=1, max_length=30)
    location: dict[str, Any]
    catchment_geom: dict[str, Any] | None = None

    base_kg: Decimal = Field(
        default=Decimal("0"), ge=0, max_digits=12, decimal_places=2
    )
    container_capacity_kg: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )

    service_days: list[int] = Field(default_factory=list)
    intra_dist_m: int = Field(default=0, ge=0)
    intra_time_s: int = Field(default=0, ge=0)
    is_synthetic: bool = True

    @field_validator("location")
    @classmethod
    def validate_location(cls, value):
        if value.get("type") != "Point":
            raise ValueError("Location must be a GeoJSON Point")

        coordinates = value.get("coordinates")

        if not isinstance(coordinates, list) or len(coordinates) != 2:
            raise ValueError("Point requires longitude and latitude")

        lon, lat = coordinates

        if any(
            isinstance(v, bool)
            or not isinstance(v, (int, float))
            or not math.isfinite(v)
            for v in coordinates
        ):
            raise ValueError("Coordinates must be finite numbers")

        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Coordinates outside valid geographic range")

        return value

    @field_validator("catchment_geom")
    @classmethod
    def validate_catchment(cls, value):
        if value is None:
            return value

        if value.get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError("Catchment must be Polygon or MultiPolygon")

        if not value.get("coordinates"):
            raise ValueError("Catchment coordinates are required")

        return value


class CollectionPointRead(BaseModel):
    id: UUID
    tenant_id: UUID
    sector_id: UUID
    node_type: str
    location: dict[str, Any]
    catchment_geom: dict[str, Any] | None
    base_kg: Decimal
    container_capacity_kg: Decimal | None
    service_days: list[int]
    intra_dist_m: int
    intra_time_s: int
    is_synthetic: bool
