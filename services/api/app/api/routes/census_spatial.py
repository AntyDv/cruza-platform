from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import staff
from app.core.database import get_db

router = APIRouter(
    prefix="/census-population",
    tags=["census-population"],
)


@router.get("/blocks/geojson")
async def list_census_blocks_geojson(
    ubigeo: str | None = Query(default=None, pattern=r"^\d{6}$"),
    limit: int = Query(default=2000, ge=1, le=5000),
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    if ubigeo and ubigeo != user.ubigeo:
        return {"type": "FeatureCollection", "features": []}
    ubigeo = user.ubigeo
    if not await db.scalar(
        text("SELECT to_regclass('public.census_block_population_spatial_v1')")
    ):
        from fastapi import HTTPException

        raise HTTPException(503, "Capa censal no instalada")
    query = """
        SELECT
            source_manzana_id,
            ubigeo,
            district_name,
            redatam_district_code,
            manzana_number,
            population_factor_sum,
            source_year,
            population_source_id,
            population_measure,
            crosswalk_status,
            wfs_idmanzana,
            codccpp,
            zona,
            manzana,
            geometry_source,
            geometry_source_layer,
            ST_AsGeoJSON(geom, 6)::json AS geometry
        FROM public.census_block_population_spatial_v1
    """

    params = {"limit": limit}

    if ubigeo:
        query += " WHERE ubigeo = :ubigeo"
        params["ubigeo"] = ubigeo

    query += """
        ORDER BY ubigeo, codccpp, zona, manzana
        LIMIT :limit
    """

    result = await db.execute(text(query), params)

    features = []

    for row in result.mappings().all():
        properties = {key: value for key, value in row.items() if key != "geometry"}

        features.append(
            {
                "type": "Feature",
                "id": properties["source_manzana_id"],
                "geometry": row["geometry"],
                "properties": properties,
            }
        )

    return {
        "type": "FeatureCollection",
        "name": "CRUZA_SRC09_INEI_2017",
        "features": features,
    }
