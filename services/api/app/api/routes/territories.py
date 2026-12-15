from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.tenant import Tenant
from app.schemas.territory import TerritoryCreate, TerritoryRead

router = APIRouter(prefix="/territories", tags=["territories"])


@router.get("", response_model=list[TerritoryRead])
async def list_territories(
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Tenant)

    if q and q.strip():
        stmt = stmt.where(Tenant.name.ilike(f"%{q.strip()}%"))

    stmt = stmt.order_by(Tenant.name).limit(limit)

    result = await db.scalars(stmt)
    return list(result.all())


@router.get("/{ubigeo}", response_model=TerritoryRead)
async def get_territory(
    ubigeo: str,
    db: AsyncSession = Depends(get_db),
):
    territory = await db.scalar(
        select(Tenant).where(Tenant.ubigeo == ubigeo)
    )

    if territory is None:
        raise HTTPException(
            status_code=404,
            detail="Territory not found",
        )

    return territory


@router.post(
    "",
    response_model=TerritoryRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_territory(
    payload: TerritoryCreate,
    db: AsyncSession = Depends(get_db),
):
    if not payload.name.strip():
        raise HTTPException(422, "Territory name cannot be empty")

    existing = await db.scalar(
        select(Tenant.id).where(Tenant.ubigeo == payload.ubigeo)
    )

    if existing is not None:
        raise HTTPException(409, "UBIGEO already registered")

    territory = Tenant(
        name=payload.name.strip(),
        ubigeo=payload.ubigeo,
        config_json=payload.config_json,
    )

    db.add(territory)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Territory already registered",
        ) from exc

    await db.refresh(territory)
    return territory
