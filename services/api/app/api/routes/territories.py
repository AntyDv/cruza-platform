from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import staff
from app.core.database import get_db
from app.models.tenant import Tenant
from app.schemas.territory import TerritoryCreate, TerritoryRead

router = APIRouter(prefix="/territories", tags=["territories"])


@router.get("", response_model=list[TerritoryRead])
async def list_territories(
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    stmt = select(Tenant).where(Tenant.id == user.tenant_id)

    if q and q.strip():
        stmt = stmt.where(Tenant.name.ilike(f"%{q.strip()}%"))

    stmt = stmt.order_by(Tenant.name).limit(limit)

    result = await db.scalars(stmt)
    return list(result.all())


@router.get("/{ubigeo}", response_model=TerritoryRead)
async def get_territory(
    ubigeo: str,
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    territory = await db.scalar(
        select(Tenant).where(Tenant.ubigeo == ubigeo, Tenant.id == user.tenant_id)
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
    user=Depends(staff),
):
    # Municipal users cannot provision another municipality. Use the local bootstrap.
    raise HTTPException(403, "El alta municipal requiere aprovisionamiento local")
