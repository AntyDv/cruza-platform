from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ScenarioCreate(BaseModel):
    tenant_id: UUID
    generator: Literal["G1", "G2"] = "G1"
    seed: int = Field(default=42, ge=0)
    start_date: date

    sigma: float = Field(default=0.20, ge=0.15, le=0.25)
    monday_multiplier: float = Field(default=1.30, ge=1.25, le=1.35)
    event_multiplier: float = Field(default=1.30, ge=1.25, le=1.35)

    event_dates: list[date] = Field(default_factory=list)
    rainfall_multipliers: dict[str, float] = Field(default_factory=dict)

    # Parámetros provisionales de ingeniería: requieren sensibilidad.
    sector_sigma: float = Field(default=0.10, ge=0, le=0.5)
    local_event_probability: float = Field(default=0.05, ge=0, le=1)

    @field_validator("rainfall_multipliers")
    @classmethod
    def validate_rainfall(cls, value):
        if any(v <= 0 for v in value.values()):
            raise ValueError("Los multiplicadores de lluvia deben ser positivos")
        return value


class ScenarioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    generator: str
    seed: int
    split: str
    start_date: date
    days: int
    params_json: dict[str, Any]
    created_at: datetime


class ScenarioCreated(ScenarioRead):
    demand_records: int


class DemandTruthRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    scenario_id: UUID
    point_id: UUID
    demand_date: date
    kg_true: float
    is_synthetic: bool
