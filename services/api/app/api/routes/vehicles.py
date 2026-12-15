from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import staff
from app.core.database import get_db
from app.models.source_registry import SourceRegistry
from app.models.tenant import Tenant
from app.models.vehicle import Vehicle
from app.schemas.vehicle import VehicleCreate, VehicleRead

router = APIRouter(prefix="/vehicles", tags=["fleet"])


@router.get("", response_model=list[VehicleRead])
async def list_vehicles(
    tenant_id: UUID | None = None,
    vehicle_status: Literal["ACTIVE", "MAINTENANCE", "INACTIVE"] | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    stmt = select(Vehicle).where(Vehicle.tenant_id == user.tenant_id)

    if tenant_id:
        stmt = stmt.where(Vehicle.tenant_id == tenant_id)

    if vehicle_status:
        stmt = stmt.where(Vehicle.status == vehicle_status)

    stmt = stmt.order_by(Vehicle.code).limit(limit)

    result = await db.scalars(stmt)
    return list(result.all())


@router.get("/{vehicle_id}", response_model=VehicleRead)
async def get_vehicle(
    vehicle_id: UUID,
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    vehicle = await db.get(Vehicle, vehicle_id)

    if vehicle is None or vehicle.tenant_id != user.tenant_id:
        raise HTTPException(404, "Vehicle not found")

    return vehicle


@router.post(
    "",
    response_model=VehicleRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_vehicle(
    payload: VehicleCreate,
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    tenant = await db.get(Tenant, payload.tenant_id)

    if tenant is None or tenant.id != user.tenant_id:
        raise HTTPException(404, "Territory not found")

    if payload.source_id is not None:
        source = await db.get(SourceRegistry, payload.source_id)

        if source is None or source.tenant_id != user.tenant_id:
            raise HTTPException(404, "Source not found")

    vehicle = Vehicle(**payload.model_dump())

    db.add(vehicle)

    try:
        await db.commit()
        await db.refresh(vehicle)
        return vehicle

    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            409,
            "Vehicle code already registered or invalid data",
        ) from exc
