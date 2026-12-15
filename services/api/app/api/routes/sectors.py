import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.sector import Sector
from app.models.tenant import Tenant
from app.schemas.sector import SectorCreate, SectorRead

router = APIRouter(
    prefix="/territories/{ubigeo}/sectors",
    tags=["sectors"],
)


@router.get("", response_model=list[SectorRead])
async def list_sectors(
    ubigeo: str,
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(
            Sector,
            func.ST_AsGeoJSON(Sector.geom).label("geometry"),
        )
        .join(Tenant, Tenant.id == Sector.tenant_id)
        .where(Tenant.ubigeo == ubigeo)
        .order_by(Sector.name)
    )

    result = await db.execute(stmt)

    return [
        SectorRead(
            id=sector.id,
            tenant_id=sector.tenant_id,
            name=sector.name,
            geometry=json.loads(geometry),
        )
        for sector, geometry in result.all()
    ]


@router.post(
    "",
    response_model=SectorRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_sector(
    ubigeo: str,
    payload: SectorCreate,
    db: AsyncSession = Depends(get_db),
):
    tenant = await db.scalar(
        select(Tenant).where(Tenant.ubigeo == ubigeo)
    )

    if tenant is None:
        raise HTTPException(404, "Territory not found")

    existing = await db.scalar(
        select(Sector.id).where(
            Sector.tenant_id == tenant.id,
            Sector.name == payload.name.strip(),
        )
    )

    if existing:
        raise HTTPException(409, "Sector already exists")

    geometry_json = json.dumps(
        payload.geometry,
        ensure_ascii=False,
    )

    geometry_expression = func.ST_SetSRID(
        func.ST_GeomFromGeoJSON(geometry_json),
        4326,
    )

    try:
        valid = await db.scalar(
            select(func.ST_IsValid(geometry_expression))
        )

        if not valid:
            raise HTTPException(422, "Invalid polygon geometry")

        sector = Sector(
            tenant_id=tenant.id,
            name=payload.name.strip(),
            geom=geometry_expression,
        )

        db.add(sector)
        await db.commit()
        await db.refresh(sector)

        geometry = await db.scalar(
            select(func.ST_AsGeoJSON(Sector.geom)).where(
                Sector.id == sector.id
            )
        )

        return SectorRead(
            id=sector.id,
            tenant_id=sector.tenant_id,
            name=sector.name,
            geometry=json.loads(geometry),
        )

    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "Sector already registered") from exc

    except SQLAlchemyError as exc:
        await db.rollback()
        raise HTTPException(
            422,
            "Could not process sector geometry",
        ) from exc
