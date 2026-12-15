"""Local bootstrap. Read the credential interactively, never from argv."""

import argparse
import asyncio
import sys
from getpass import getpass

from app.api.routes.municipal import StaffCreate
from app.core.access import audit
from app.core.database import SessionLocal
from app.core.driver_auth import hash_password
from app.models.tenant import Tenant
from app.schemas.territory import TerritoryCreate
from sqlalchemy import select, text


async def bootstrap(name, ubigeo, username, password):
    municipality = TerritoryCreate(name=name, ubigeo=ubigeo)
    account = StaffCreate(username=username, password=password, role="ADMIN")
    async with SessionLocal() as db:
        tenant = await db.scalar(select(Tenant).where(Tenant.ubigeo == ubigeo))
        if tenant is None:
            tenant = Tenant(**municipality.model_dump())
            db.add(tenant)
            await db.flush()
        actor = await db.scalar(
            text("""INSERT INTO municipal_users(tenant_id,username,password_hash,role)
            VALUES(:t,:u,:pw,'ADMIN') RETURNING id"""),
            dict(t=tenant.id, u=account.username, pw=hash_password(password)),
        )
        await audit(db, tenant.id, actor, "BOOTSTRAP")
        await db.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ["name", "ubigeo", "username"]:
        parser.add_argument("--" + arg, required=True)
    args = parser.parse_args()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(
        bootstrap(
            **vars(args),
            password=getpass("Contraseña municipal (mínimo 12 caracteres): "),
        )
    )
