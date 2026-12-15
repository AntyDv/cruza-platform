from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DriverShiftRead(BaseModel):
    id: UUID
    driver_id: UUID
    vehicle_id: UUID
    status: Literal["ACTIVE", "PAUSED", "FINISHED"]
    started_at: datetime
    paused_at: datetime | None
    resumed_at: datetime | None
    finished_at: datetime | None


class ShiftEventBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    recorded_at: datetime

    @field_validator("recorded_at")
    @classmethod
    def require_timezone_and_normalize(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("recorded_at must include a timezone")
        return value.astimezone(timezone.utc)


class PositionEvent(ShiftEventBase):
    event_type: Literal["POSITION"]
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(gt=0, le=10000)


class SectorConfirmedEvent(ShiftEventBase):
    event_type: Literal["SECTOR_CONFIRMED"]
    sector_id: UUID
    stop_id: UUID | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, validate_default=True, ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, gt=0, le=10000)

    @field_validator("longitude")
    @classmethod
    def require_coordinate_pair(
        cls, value: float | None, info
    ) -> float | None:
        latitude = info.data.get("latitude")
        if (latitude is None) != (value is None):
            raise ValueError("latitude and longitude must be provided together")
        return value


class IncidentEvent(ShiftEventBase):
    event_type: Literal["INCIDENT"]
    incident_type: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=2000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, validate_default=True, ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, gt=0, le=10000)

    @field_validator("longitude")
    @classmethod
    def require_coordinate_pair(
        cls, value: float | None, info
    ) -> float | None:
        latitude = info.data.get("latitude")
        if (latitude is None) != (value is None):
            raise ValueError("latitude and longitude must be provided together")
        return value


class ShiftFinishedEvent(ShiftEventBase):
    event_type: Literal["SHIFT_FINISHED"]


ShiftEvent = Annotated[
    PositionEvent | SectorConfirmedEvent | IncidentEvent | ShiftFinishedEvent,
    Field(discriminator="event_type"),
]


class ShiftEventsSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[ShiftEvent] = Field(min_length=1, max_length=100)


class ShiftEventsSyncResponse(BaseModel):
    accepted: list[UUID]
    duplicate: list[UUID]
