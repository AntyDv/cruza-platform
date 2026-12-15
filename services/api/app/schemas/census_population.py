from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CensusBlockPopulationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ubigeo: str
    district_name: str
    census_year: int
    redatam_district_code: int
    manzana_id: str
    manzana_number: int | None
    population_factor_sum: Decimal
    source_code: str
    population_measure: str
    spatial_status: str


class CensusDistrictSummary(BaseModel):
    ubigeo: str
    district_name: str
    census_year: int
    manzana_records: int
    special_code_88888: int
    population_factor_sum: Decimal
