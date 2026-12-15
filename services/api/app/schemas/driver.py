from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AssignedVehicleRead(BaseModel):
    id: UUID
    code: str
    vehicle_type: str
    status: str


class DriverRead(BaseModel):
    id: UUID
    display_name: str
    license_number: str | None
    territory_ubigeo: str
    assigned_vehicle: AssignedVehicleRead | None


class DriverLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class DriverLoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
    driver: DriverRead
