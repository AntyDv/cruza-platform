import asyncio
import sys
from getpass import getpass
from uuid import UUID, uuid4

from app.core.database import SessionLocal
from app.core.driver_auth import hash_password
from app.models.driver import Driver, DriverVehicleAssignment
from app.models.tenant import Tenant
from app.models.vehicle import Vehicle
from sqlalchemy import select


def _tenant_query(value: str):
    try:
        tenant_id = UUID(value)
    except ValueError:
        return select(Tenant).where(Tenant.ubigeo == value)
    return select(Tenant).where(Tenant.id == tenant_id)


async def provision_driver() -> None:
    tenant_value = input("Tenant UUID or UBIGEO: ").strip()
    display_name = input("Driver name: ").strip()
    username = input("Username: ").strip().lower()
    license_number = input("License number (optional): ").strip() or None
    vehicle_code = input("Active vehicle code (optional): ").strip() or None
    password = getpass("Password (minimum 12 characters): ")
    confirmation = getpass("Confirm password: ")

    if not display_name or not username:
        raise SystemExit("Driver name and username are required.")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    async with SessionLocal() as db:
        tenant = await db.scalar(_tenant_query(tenant_value))
        if tenant is None:
            raise SystemExit("Tenant not found.")

        vehicle = None
        if vehicle_code:
            vehicle = await db.scalar(
                select(Vehicle).where(
                    Vehicle.tenant_id == tenant.id,
                    Vehicle.code == vehicle_code,
                    Vehicle.status == "ACTIVE",
                )
            )
            if vehicle is None:
                raise SystemExit("Active vehicle not found in the selected tenant.")

        driver = Driver(
            id=uuid4(),
            tenant_id=tenant.id,
            username=username,
            display_name=display_name,
            license_number=license_number,
            password_hash=hash_password(password),
            role="DRIVER",
            is_active=True,
        )
        db.add(driver)
        if vehicle is not None:
            db.add(
                DriverVehicleAssignment(
                    tenant_id=tenant.id,
                    driver_id=driver.id,
                    vehicle_id=vehicle.id,
                    is_active=True,
                )
            )
        try:
            await db.commit()
        except Exception:
            await db.rollback()
            raise
    print(f"Provisioned driver {username} for tenant {tenant.ubigeo}.")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(provision_driver())
