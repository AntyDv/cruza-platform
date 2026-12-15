from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


VehicleStatus = Literal["ACTIVE", "MAINTENANCE", "INACTIVE"]

DataClass = Literal[
    "OBSERVED",
    "OFFICIAL_ESTIMATED",
    "DERIVED",
    "SIMULATED",
    "MISSING",
]


class VehicleCreate(BaseModel):
    tenant_id: UUID
    code: str = Field(min_length=2, max_length=40)
    vehicle_type: str = Field(min_length=2, max_length=80)

    status: VehicleStatus = "INACTIVE"

    body_volume_m3: Decimal | None = Field(default=None, gt=0)
    payload_capacity_kg: Decimal | None = Field(default=None, gt=0)

    body_length_m: Decimal | None = Field(default=None, gt=0)
    body_width_m: Decimal | None = Field(default=None, gt=0)
    body_height_m: Decimal | None = Field(default=None, gt=0)

    source_id: UUID | None = None
    data_class: DataClass = "MISSING"

    valid_from: date | None = None
    valid_until: date | None = None


class VehicleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    code: str
    vehicle_type: str
    status: str

    body_volume_m3: Decimal | None
    payload_capacity_kg: Decimal | None

    body_length_m: Decimal | None
    body_width_m: Decimal | None
    body_height_m: Decimal | None

    source_id: UUID | None
    data_class: str

    valid_from: date | None
    valid_until: date | None
    created_at: datetime
