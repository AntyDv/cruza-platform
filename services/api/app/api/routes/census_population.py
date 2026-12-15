from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import staff
from app.core.database import get_db
from app.models.census_block_population import CensusBlockPopulation
from app.schemas.census_population import (
    CensusBlockPopulationRead,
    CensusDistrictSummary,
)

router = APIRouter(
    prefix="/census-population",
    tags=["census-population"],
)


@router.get(
    "/blocks",
    response_model=list[CensusBlockPopulationRead],
)
async def list_census_blocks(
    ubigeo: str | None = Query(
        default=None,
        pattern=r"^\d{6}$",
    ),
    limit: int = Query(default=100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    stmt = select(CensusBlockPopulation).where(
        CensusBlockPopulation.tenant_id == user.tenant_id
    )

    if ubigeo:
        stmt = stmt.where(CensusBlockPopulation.ubigeo == ubigeo)

    stmt = stmt.order_by(
        CensusBlockPopulation.ubigeo,
        CensusBlockPopulation.manzana_id,
    ).limit(limit)

    result = await db.scalars(stmt)
    return list(result.all())


@router.get(
    "/summary",
    response_model=list[CensusDistrictSummary],
)
async def census_population_summary(
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    model = CensusBlockPopulation

    stmt = (
        select(
            model.ubigeo.label("ubigeo"),
            model.district_name.label("district_name"),
            model.census_year.label("census_year"),
            func.count(model.id).label("manzana_records"),
            func.sum(
                case(
                    (model.manzana_number == 88888, 1),
                    else_=0,
                )
            ).label("special_code_88888"),
            func.sum(model.population_factor_sum).label("population_factor_sum"),
        )
        .where(model.tenant_id == user.tenant_id)
        .group_by(
            model.ubigeo,
            model.district_name,
            model.census_year,
        )
        .order_by(model.ubigeo)
    )

    result = await db.execute(stmt)
    return [dict(row._mapping) for row in result.all()]
