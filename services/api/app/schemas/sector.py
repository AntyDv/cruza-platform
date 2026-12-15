from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class SectorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    geometry: dict[str, Any]

    @field_validator("geometry")
    @classmethod
    def validate_geometry(cls, value):
        if value.get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError("Only Polygon and MultiPolygon are supported")

        if not value.get("coordinates"):
            raise ValueError("Geometry coordinates are required")

        return value


class SectorRead(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    geometry: dict[str, Any]
