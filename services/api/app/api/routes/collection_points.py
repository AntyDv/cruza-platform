import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.sector import Sector
from app.models.tenant import Tenant
from app.models.collection_point import CollectionPoint
from app.schemas.collection_point import (
    CollectionPointCreate,
    CollectionPointRead,
)

router = APIRouter(
    prefix="/territories/{ubigeo}/sectors/{sector_id}/collection-points",
    tags=["collection-points"],
)


async def get_sector(db, ubigeo, sector_id):
    sector = await db.scalar(
        select(Sector)
        .join(Tenant, Tenant.id == Sector.tenant_id)
        .where(
            Tenant.ubigeo == ubigeo,
            Sector.id == sector_id,
        )
    )

    if sector is None:
        raise HTTPException(404, "Sector not found")

    return sector


async def serialize_point(db, point_id):
    result = await db.execute(
        select(
            CollectionPoint,
            func.ST_AsGeoJSON(CollectionPoint.location),
            func.ST_AsGeoJSON(CollectionPoint.catchment_geom),
        ).where(CollectionPoint.id == point_id)
    )

    row = result.one()
    point, location_json, catchment_json = row

    return CollectionPointRead(
        id=point.id,
        tenant_id=point.tenant_id,
        sector_id=point.sector_id,
        node_type=point.node_type,
        location=json.loads(location_json),
        catchment_geom=(
            json.loads(catchment_json) if catchment_json else None
        ),
        base_kg=point.base_kg,
        container_capacity_kg=point.container_capacity_kg,
        service_days=point.service_days,
        intra_dist_m=point.intra_dist_m,
        intra_time_s=point.intra_time_s,
        is_synthetic=point.is_synthetic,
    )


@router.get("", response_model=list[CollectionPointRead])
async def list_collection_points(
    ubigeo: str,
    sector_id: str,
    db: AsyncSession = Depends(get_db),
):
    sector = await get_sector(db, ubigeo, sector_id)

    result = await db.scalars(
        select(CollectionPoint)
        .where(CollectionPoint.sector_id == sector.id)
        .order_by(CollectionPoint.id)
    )

    points = result.all()

    return [
        await serialize_point(db, point.id)
        for point in points
    ]


@router.post(
    "",
    response_model=CollectionPointRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_collection_point(
    ubigeo: str,
    sector_id: str,
    payload: CollectionPointCreate,
    db: AsyncSession = Depends(get_db),
):
    sector = await get_sector(db, ubigeo, sector_id)

    location_expression = func.ST_SetSRID(
        func.ST_GeomFromGeoJSON(
            json.dumps(payload.location)
        ),
        4326,
    )

    catchment_expression = None

    if payload.catchment_geom is not None:
        catchment_expression = func.ST_SetSRID(
            func.ST_GeomFromGeoJSON(
                json.dumps(payload.catchment_geom)
            ),
            4326,
        )

        valid = await db.scalar(
            select(func.ST_IsValid(catchment_expression))
        )

        if not valid:
            raise HTTPException(422, "Invalid catchment geometry")

    point = CollectionPoint(
        tenant_id=sector.tenant_id,
        sector_id=sector.id,
        node_type=payload.node_type.strip(),
        location=location_expression,
        catchment_geom=catchment_expression,
        base_kg=payload.base_kg,
        container_capacity_kg=payload.container_capacity_kg,
        service_days=payload.service_days,
        intra_dist_m=payload.intra_dist_m,
        intra_time_s=payload.intra_time_s,
        is_synthetic=payload.is_synthetic,
    )

    db.add(point)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "Collection point conflict") from exc
    except SQLAlchemyError as exc:
        await db.rollback()
        raise HTTPException(
            500, "Could not save collection point"
        ) from exc

    return await serialize_point(db, point.id)
