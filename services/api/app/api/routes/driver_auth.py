import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.core.driver_auth import (
    TOKEN_TTL,
    AuthenticatedDriver,
    create_access_token,
    get_current_driver,
    verify_password,
)
from app.models.driver import Driver, DriverSession, DriverVehicleAssignment
from app.models.tenant import Tenant
from app.models.vehicle import Vehicle
from app.schemas.driver import (
    AssignedVehicleRead,
    DriverLoginRequest,
    DriverLoginResponse,
    DriverRead,
)

router = APIRouter(prefix="/auth", tags=["driver-auth"])


async def _assigned_vehicle(db: AsyncSession, driver: Driver) -> Vehicle | None:
    return await db.scalar(
        select(Vehicle)
        .join(
            DriverVehicleAssignment,
            DriverVehicleAssignment.vehicle_id == Vehicle.id,
        )
        .where(
            DriverVehicleAssignment.driver_id == driver.id,
            DriverVehicleAssignment.tenant_id == driver.tenant_id,
            DriverVehicleAssignment.is_active.is_(True),
            Vehicle.tenant_id == driver.tenant_id,
            Vehicle.status == "ACTIVE",
            Vehicle.data_class == "OBSERVED",
        )
        .order_by(DriverVehicleAssignment.assigned_at.desc())
        .limit(1)
    )


async def driver_profile(db: AsyncSession, driver: Driver) -> DriverRead:
    vehicle = await _assigned_vehicle(db, driver)
    tenant = await db.get(Tenant, driver.tenant_id)
    assignment = (
        AssignedVehicleRead(
            id=vehicle.id,
            code=vehicle.code,
            vehicle_type=vehicle.vehicle_type,
            status=vehicle.status,
        )
        if vehicle is not None
        else None
    )
    return DriverRead(
        id=driver.id,
        display_name=driver.display_name,
        license_number=driver.license_number,
        territory_ubigeo=tenant.ubigeo if tenant is not None else "",
        assigned_vehicle=assignment,
    )


@router.post("/driver/login", response_model=DriverLoginResponse)
async def driver_login(
    payload: DriverLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    driver = await db.scalar(select(Driver).where(Driver.username == payload.username))
    valid_password = await run_in_threadpool(
        verify_password,
        payload.password,
        driver.password_hash if driver is not None else None,
    )
    if (
        driver is None
        or not driver.is_active
        or driver.role != "DRIVER"
        or not valid_password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    now = datetime.now(timezone.utc)
    jti = uuid.uuid4()
    expires_at = now + TOKEN_TTL
    token = create_access_token(driver.id, jti, now)
    db.add(
        DriverSession(
            jti=jti,
            driver_id=driver.id,
            issued_at=now,
            expires_at=expires_at,
        )
    )
    await db.commit()
    return DriverLoginResponse(
        access_token=token,
        expires_at=expires_at,
        driver=await driver_profile(db, driver),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def driver_logout(
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    current.session.revoked_at = datetime.now(timezone.utc)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


drivers_router = APIRouter(prefix="/drivers", tags=["drivers"])


@drivers_router.get("/me", response_model=DriverRead)
async def get_my_driver(
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    return await driver_profile(db, current.driver)


@drivers_router.get("/me/vehicle", response_model=AssignedVehicleRead)
async def get_my_vehicle(
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    vehicle = await _assigned_vehicle(db, current.driver)
    if vehicle is None:
        raise HTTPException(status_code=404, detail="No active vehicle assigned")
    return AssignedVehicleRead(
        id=vehicle.id,
        code=vehicle.code,
        vehicle_type=vehicle.vehicle_type,
        status=vehicle.status,
    )
