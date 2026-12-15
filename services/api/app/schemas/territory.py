from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TerritoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    ubigeo: str = Field(pattern=r"^\d{6}$")
    config_json: dict[str, Any] = Field(default_factory=dict)


class TerritoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    ubigeo: str
    config_json: dict[str, Any]
