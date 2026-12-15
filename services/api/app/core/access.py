from dataclasses import dataclass
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.driver_auth import get_current_driver

Database = Annotated[AsyncSession, Depends(get_db)]
Credentials = Annotated[
    HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
]


@dataclass(frozen=True)
class Principal:
    id: UUID
    tenant_id: UUID
    username: str
    role: str
    ubigeo: str
    municipality: str


def digest(token):
    return sha256(token.encode()).hexdigest()


async def audit(db, tenant_id, actor, action):
    await db.execute(
        text("""
        INSERT INTO operation_audit(tenant_id,actor,action)
        VALUES(:tenant,:actor,:action)
    """),
        dict(tenant=tenant_id, actor=actor, action=action),
    )


async def staff(request: Request, db: Database, credentials: Credentials) -> Principal:
    if not credentials:
        raise HTTPException(401, "Inicia sesión")
    row = (
        (
            await db.execute(
                text("""
        SELECT u.id,u.tenant_id,u.username,u.role,t.ubigeo,t.name AS municipality
        FROM municipal_sessions s JOIN municipal_users u ON u.id=s.user_id
        JOIN tenants t ON t.id=u.tenant_id
        WHERE digest=:key AND revoked_at IS NULL AND expires_at>now() AND u.active
    """),
                {"key": digest(credentials.credentials)},
            )
        )
        .mappings()
        .one_or_none()
    )
    if not row:
        raise HTTPException(401, "Sesión inválida o vencida")
    user = Principal(**row)
    if request.path_params.get("ubigeo", user.ubigeo) != user.ubigeo:
        raise HTTPException(404, "Municipio no disponible")
    if request.method not in ("GET", "HEAD"):
        if user.role != "ADMIN" and not request.url.path.endswith("/auth/admin/logout"):
            raise HTTPException(403, "Se requiere el rol ADMIN")
        await audit(
            db, user.tenant_id, user.id, request.method + " " + request.url.path
        )
    return user


Staff = Annotated[Principal, Depends(staff)]


async def sector_reader(request: Request, db: Database, credentials: Credentials):
    if request.method == "GET" and credentials and "." in credentials.credentials:
        current = await get_current_driver(credentials, db)
        local = await db.scalar(
            text("SELECT ubigeo FROM tenants WHERE id=:id"),
            {"id": current.driver.tenant_id},
        )
        if local != request.path_params["ubigeo"]:
            raise HTTPException(404, "Municipio no disponible")
        return
    await staff(request, db, credentials)
