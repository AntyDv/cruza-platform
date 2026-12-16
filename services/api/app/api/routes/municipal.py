from datetime import datetime, timezone
from secrets import token_urlsafe
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import text, update
from starlette.concurrency import run_in_threadpool

from app.core.access import Credentials, Database, Staff, audit, digest
from app.core.driver_auth import hash_password, verify_password
from app.models.driver import Driver, DriverSession
from app.schemas.driver import DriverLoginRequest
from app.schemas.vehicle import VehicleStatus

router = APIRouter(tags=["municipal"])


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Account(Input):
    username: str = Field(min_length=2, max_length=80)
    password: SecretStr = Field(min_length=12, max_length=256)


class StaffCreate(Account):
    role: Literal["ADMIN", "SUPERVISOR"]


class DriverCreate(Account):
    display_name: str = Field(min_length=1, max_length=160)
    license_number: str | None = Field(None, max_length=80)


class UserChange(Input):
    active: bool
    role: Literal["ADMIN", "SUPERVISOR"]


class DriverChange(Input):
    active: bool


class Config(Input):
    name: str = Field(min_length=2, max_length=120)
    contact: str = Field(max_length=150)


class FleetChange(Input):
    status: VehicleStatus


class Assignment(Input):
    vehicle_id: UUID | None


class Route(Input):
    name: str = Field(min_length=2, max_length=120)
    point_ids: list[UUID] = Field(min_length=1, max_length=500)


class Service(Input):
    vehicle_id: UUID
    route_id: UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class Window(Input):
    sector_id: UUID
    earliest: AwareDatetime
    latest: AwareDatetime


class Notice(Input):
    sector_id: UUID
    message: str = Field(min_length=1, max_length=360)
    expires_at: AwareDatetime


class Resolution(Input):
    resolution: str = Field(min_length=1, max_length=500)


async def rows(db, query, **values):
    return (await db.execute(text(query), values)).mappings().all()


async def require(db, query, **values):
    row = (await db.execute(text(query), values)).mappings().first()
    if not row:
        raise HTTPException(404, "Registro no disponible en este municipio")
    return row


async def save(db, query, **values):
    row = await require(db, query, **values)
    await db.commit()
    return row


@router.post("/auth/admin/login")
async def login(payload: DriverLoginRequest, db: Database):
    user = (
        (
            await db.execute(
                text("SELECT * FROM municipal_users WHERE username=:name"),
                dict(name=payload.username),
            )
        )
        .mappings()
        .first()
    )
    valid = await run_in_threadpool(
        verify_password, payload.password, user["password_hash"] if user else None
    )
    if not valid or not user["active"]:
        raise HTTPException(401, "Credenciales inválidas")
    token = token_urlsafe(48)
    await audit(db, user["tenant_id"], user["id"], "LOGIN")
    result = await save(
        db,
        """INSERT INTO municipal_sessions(digest,user_id,expires_at)
        VALUES (:key,:id,now()+interval '20 minutes') RETURNING expires_at""",
        key=digest(token),
        id=user["id"],
    )
    return dict(access_token=token, token_type="bearer", **result)


@router.post("/auth/admin/logout", status_code=204)
async def logout(db: Database, user: Staff, credentials: Credentials):
    await db.execute(
        text("UPDATE municipal_sessions SET revoked_at=now() WHERE digest=:key"),
        {"key": digest(credentials.credentials)},
    )
    await db.commit()


@router.get("/admin/me")
async def me(db: Database, user: Staff):
    return dict(
        **vars(user),
        contact=await db.scalar(
            text("SELECT config_json->>'contact' FROM tenants WHERE id=:t"),
            dict(t=user.tenant_id),
        ),
    )


@router.patch("/admin/municipality")
async def configure(payload: Config, db: Database, user: Staff):
    return await save(
        db,
        """UPDATE tenants SET name=:name,
       config_json=config_json || jsonb_build_object('contact',CAST(:contact AS text))
       WHERE id=:t RETURNING id,name""",
        t=user.tenant_id,
        **payload.model_dump(),
    )


@router.get("/admin/users")
async def users(db: Database, user: Staff):
    if user.role != "ADMIN":
        raise HTTPException(403, "Se requiere el rol ADMIN")
    return await rows(
        db,
        "SELECT id,username,role,active FROM municipal_users WHERE tenant_id=:t ORDER BY username",
        t=user.tenant_id,
    )


@router.post("/admin/users", status_code=201)
async def add_user(payload: StaffCreate, db: Database, user: Staff):
    return await save(
        db,
        """INSERT INTO municipal_users(tenant_id,username,password_hash,role)
      VALUES(:t,:name,:pw,:role) RETURNING id,username,role,active""",
        t=user.tenant_id,
        name=payload.username,
        role=payload.role,
        pw=await run_in_threadpool(hash_password, payload.password.get_secret_value()),
    )


@router.patch("/admin/users/{id}")
async def change_user(id: UUID, payload: UserChange, db: Database, user: Staff):
    if id == user.id:
        raise HTTPException(409, "No puedes cambiar tus propios permisos")
    result = await require(
        db,
        """UPDATE municipal_users SET active=:active,role=:role
       WHERE id=:id AND tenant_id=:t RETURNING id,role,active""",
        t=user.tenant_id,
        id=id,
        **payload.model_dump(),
    )
    await db.execute(
        text(
            "UPDATE municipal_sessions SET revoked_at=now() WHERE user_id=:id AND revoked_at IS NULL"
        ),
        dict(id=id),
    )
    await db.commit()
    return result


@router.get("/admin/drivers")
async def drivers(db: Database, user: Staff):
    return await rows(
        db,
        """SELECT d.id,d.username,d.display_name,d.is_active,a.vehicle_id,v.code
       FROM drivers d LEFT JOIN driver_vehicle_assignments a ON a.driver_id=d.id AND a.is_active AND a.tenant_id=d.tenant_id
       LEFT JOIN vehicles v ON v.id=a.vehicle_id AND v.tenant_id=d.tenant_id
       WHERE d.tenant_id=:t ORDER BY d.display_name""",
        t=user.tenant_id,
    )


@router.post("/admin/drivers", status_code=201)
async def add_driver(payload: DriverCreate, db: Database, user: Staff):
    driver = Driver(
        tenant_id=user.tenant_id,
        **payload.model_dump(exclude={"password"}),
        password_hash=await run_in_threadpool(
            hash_password, payload.password.get_secret_value()
        ),
    )
    db.add(driver)
    await db.commit()
    return dict(id=driver.id, display_name=driver.display_name)


async def lock_driver(db, t, id):
    driver = await require(
        db,
        "SELECT is_active FROM drivers WHERE id=:id AND tenant_id=:t FOR UPDATE",
        t=t,
        id=id,
    )
    if await db.scalar(
        text("SELECT 1 FROM driver_shifts WHERE driver_id=:id AND status!='FINISHED'"),
        dict(id=id),
    ):
        raise HTTPException(409, "Hay una jornada abierta")
    return driver


@router.patch("/admin/drivers/{id}")
async def change_driver(id: UUID, payload: DriverChange, db: Database, user: Staff):
    await lock_driver(db, user.tenant_id, id)
    if not payload.active:
        await db.execute(
            update(DriverSession)
            .where(DriverSession.driver_id == id, DriverSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await db.execute(
            text(
                "UPDATE driver_vehicle_assignments SET is_active=false,ended_at=now() WHERE driver_id=:id AND is_active"
            ),
            dict(id=id),
        )
    return await save(
        db,
        "UPDATE drivers SET is_active=:active WHERE id=:id AND tenant_id=:t RETURNING id,is_active",
        id=id,
        t=user.tenant_id,
        active=payload.active,
    )


@router.patch("/vehicles/{id}")
async def fleet(id: UUID, payload: FleetChange, db: Database, user: Staff):
    await require(
        db,
        "SELECT id FROM vehicles WHERE id=:id AND tenant_id=:t FOR UPDATE",
        id=id,
        t=user.tenant_id,
    )
    if payload.status != "ACTIVE" and await db.scalar(
        text(
            "SELECT 1 FROM driver_vehicle_assignments WHERE vehicle_id=:id AND is_active"
        ),
        dict(id=id),
    ):
        raise HTTPException(409, "Retira la asignación antes de inactivar el vehículo")
    return await save(
        db,
        "UPDATE vehicles SET status=:status WHERE id=:id AND tenant_id=:t RETURNING id,status",
        id=id,
        t=user.tenant_id,
        status=payload.status,
    )


@router.put("/admin/drivers/{id}/assignment")
async def assign(id: UUID, payload: Assignment, db: Database, user: Staff):
    t = user.tenant_id
    driver = await lock_driver(db, t, id)
    if payload.vehicle_id:
        if not driver["is_active"]:
            raise HTTPException(409, "Conductor inactivo")
        await require(
            db,
            "SELECT id FROM vehicles WHERE id=:id AND tenant_id=:t AND status='ACTIVE' AND data_class='OBSERVED' FOR UPDATE",
            id=payload.vehicle_id,
            t=t,
        )
    await db.execute(
        text("""UPDATE driver_vehicle_assignments SET ended_at=now(),is_active=false
         WHERE tenant_id=:t AND driver_id=:id AND is_active"""),
        dict(t=t, id=id),
    )
    if payload.vehicle_id:
        await db.execute(
            text("""INSERT INTO driver_vehicle_assignments(id,tenant_id,driver_id,vehicle_id)
           VALUES(gen_random_uuid(),:t,:id,:vehicle)"""),
            dict(t=t, id=id, vehicle=payload.vehicle_id),
        )
    await db.commit()
    return payload


@router.get("/admin/routes")
async def routes(db: Database, user: Staff):
    return await rows(
        db,
        """SELECT r.id,r.name,array_agg(s.point_id ORDER BY s.sequence) AS point_ids
        FROM service_routes r JOIN route_stops s ON s.route_id=r.id WHERE r.tenant_id=:t
        GROUP BY r.id ORDER BY name""",
        t=user.tenant_id,
    )


@router.post("/admin/routes", status_code=201)
async def new_route(payload: Route, db: Database, user: Staff):
    t = user.tenant_id
    count = await db.scalar(
        text("""SELECT count(*) FROM collection_points
        WHERE tenant_id=:t AND id=ANY(:ids) AND NOT is_synthetic"""),
        dict(t=t, ids=payload.point_ids),
    )
    if count != len(payload.point_ids):
        raise HTTPException(422, "Usa puntos municipales reales y sin repetir")
    route = await require(
        db,
        "INSERT INTO service_routes(tenant_id,name) VALUES(:t,:name) RETURNING id,name",
        t=t,
        name=payload.name,
    )
    await db.execute(
        text("""INSERT INTO route_stops(tenant_id,route_id,point_id,sequence)
        VALUES(:t,:route,:point,:seq)"""),
        [
            dict(t=t, route=route["id"], point=p, seq=i)
            for i, p in enumerate(payload.point_ids, 1)
        ],
    )
    await db.commit()
    return route


@router.get("/admin/calendar")
async def calendar(db: Database, user: Staff):
    return await rows(
        db,
        """SELECT c.*,v.code,r.name,h.status AS shift_status,
        COALESCE((SELECT json_agg(json_build_object('sector',s.name,
          'earliest',w.earliest,'latest',w.latest) ORDER BY w.earliest,s.name)
          FROM service_windows w JOIN sectors s ON s.id=w.sector_id
          WHERE s.tenant_id=c.tenant_id AND w.service_id=c.id),'[]') AS windows
        FROM service_calendar c LEFT JOIN driver_shifts h ON h.service_id=c.id AND h.tenant_id=c.tenant_id
        JOIN vehicles v ON c.vehicle_id=v.id JOIN service_routes r ON r.id=c.route_id
        WHERE c.tenant_id=:t ORDER BY starts_at DESC LIMIT 250""",
        t=user.tenant_id,
    )


@router.post("/admin/calendar", status_code=201)
async def schedule(payload: Service, db: Database, user: Staff):
    if payload.starts_at >= payload.ends_at:
        raise HTTPException(422, "Intervalo de servicio inválido")
    params = dict(t=user.tenant_id, **payload.model_dump())
    await require(
        db,
        """SELECT id FROM vehicles WHERE id=:vehicle_id AND tenant_id=:t
        AND data_class='OBSERVED' AND status='ACTIVE' FOR UPDATE""",
        **params,
    )
    if await db.scalar(
        text("""SELECT 1 FROM service_calendar WHERE tenant_id=:t AND vehicle_id=:vehicle_id
        AND NOT cancelled AND starts_at<:ends_at AND ends_at>:starts_at"""),
        params,
    ):
        raise HTTPException(409, "Horario superpuesto")
    return await save(
        db,
        """INSERT INTO service_calendar(tenant_id,route_id,vehicle_id,starts_at,ends_at)
        SELECT :t,id,:vehicle_id,:starts_at,:ends_at FROM service_routes WHERE tenant_id=:t AND id=:route_id
        RETURNING id,starts_at,ends_at""",
        **params,
    )


@router.post("/admin/calendar/{id}/cancel")
async def cancel(id: UUID, db: Database, user: Staff):
    await require(
        db,
        "SELECT id FROM service_calendar WHERE id=:id AND tenant_id=:t FOR UPDATE",
        t=user.tenant_id,
        id=id,
    )
    if await db.scalar(
        text("SELECT 1 FROM driver_shifts WHERE service_id=:id"), dict(id=id)
    ):
        raise HTTPException(409, "El servicio ya comenzó")
    return await save(
        db,
        "UPDATE service_calendar SET cancelled=true WHERE id=:id AND tenant_id=:t RETURNING id,cancelled",
        id=id,
        t=user.tenant_id,
    )


@router.put("/admin/calendar/{id}/estimate")
async def estimate(id: UUID, payload: Window, db: Database, user: Staff):
    if payload.earliest >= payload.latest or payload.latest <= datetime.now(
        timezone.utc
    ):
        raise HTTPException(422, "Ventana inválida")
    return await save(
        db,
        """INSERT INTO service_windows(service_id,sector_id,earliest,latest)
        SELECT DISTINCT c.id,p.sector_id,:earliest,:latest FROM service_calendar c
        JOIN route_stops s ON s.route_id=c.route_id JOIN collection_points p ON p.id=s.point_id
        WHERE c.tenant_id=:t AND c.id=:id AND p.sector_id=:sector_id AND NOT c.cancelled
        AND c.starts_at<=:earliest AND c.ends_at>=:latest
        AND NOT EXISTS(SELECT 1 FROM driver_shifts h WHERE h.service_id=c.id AND h.finished_at IS NOT NULL)
        ON CONFLICT(service_id,sector_id) DO UPDATE SET earliest=:earliest,latest=:latest
        RETURNING sector_id,earliest,latest""",
        id=id,
        t=user.tenant_id,
        **payload.model_dump(),
    )


@router.post("/admin/notices", status_code=201)
async def notify(payload: Notice, db: Database, user: Staff):
    if payload.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(422, "El aviso debe tener vigencia futura")
    return await save(
        db,
        """INSERT INTO public_notices(sector_id,message,expires_at)
        SELECT id,:message,:expires_at FROM sectors WHERE id=:sector_id AND tenant_id=:t RETURNING id,message""",
        t=user.tenant_id,
        **payload.model_dump(),
    )


@router.get("/admin/notices")
async def notices(db: Database, user: Staff):
    return await rows(
        db,
        """
        SELECT n.id,n.message,n.published_at,n.expires_at,s.name AS sector
        FROM public_notices n JOIN sectors s ON n.sector_id=s.id
        WHERE s.tenant_id=:t AND n.withdrawn_at IS NULL AND n.expires_at>now()
        ORDER BY n.expires_at,n.id""",
        t=user.tenant_id,
    )


@router.post("/admin/notices/{id}/withdraw")
async def withdraw(id: UUID, db: Database, user: Staff):
    return await save(
        db,
        """
        UPDATE public_notices AS n SET withdrawn_at=COALESCE(n.withdrawn_at,now())
        FROM sectors s WHERE s.id=n.sector_id AND s.tenant_id=:t AND n.id=:id
        RETURNING n.id,n.withdrawn_at""",
        t=user.tenant_id,
        id=id,
    )


@router.get("/admin/shifts")
async def shifts(db: Database, user: Staff, offset: int = Query(0, ge=0)):
    return await rows(
        db,
        """SELECT h.id,h.status,h.started_at,h.finished_at,d.display_name,v.code,r.name,
        gps.recorded_at,gps.payload AS position,
        (SELECT count(*) FROM completed_stops WHERE service_id=h.service_id) AS completed,
        (SELECT count(*) FROM route_stops WHERE route_id=c.route_id) AS total
        FROM driver_shifts h JOIN drivers d ON d.id=h.driver_id AND d.tenant_id=h.tenant_id
        JOIN vehicles v ON v.id=h.vehicle_id AND v.tenant_id=h.tenant_id
        LEFT JOIN service_calendar c ON c.id=h.service_id LEFT JOIN service_routes r ON r.id=c.route_id
        LEFT JOIN LATERAL (SELECT recorded_at,payload FROM driver_shift_events
          WHERE tenant_id=h.tenant_id AND shift_id=h.id AND event_type='POSITION'
          ORDER BY recorded_at DESC LIMIT 1) gps ON true
        WHERE h.tenant_id=:t ORDER BY h.started_at DESC LIMIT 100 OFFSET :offset""",
        t=user.tenant_id,
        offset=offset,
    )


@router.get("/admin/shifts/{id}/events")
async def events(id: UUID, db: Database, user: Staff, offset: int = Query(0, ge=0)):
    return await rows(
        db,
        """SELECT event_id,event_type,recorded_at,payload FROM driver_shift_events
       WHERE tenant_id=:t AND shift_id=:id ORDER BY recorded_at DESC,event_id LIMIT 500 OFFSET :offset""",
        t=user.tenant_id,
        id=id,
        offset=offset,
    )


@router.get("/admin/incidents")
async def incidents(db: Database, user: Staff):
    return await rows(
        db,
        """SELECT event_id,shift_id,payload,recorded_at,resolution,resolved_at
        FROM driver_shift_events WHERE event_type='INCIDENT' AND tenant_id=:t
        ORDER BY resolved_at NULLS FIRST, recorded_at DESC LIMIT 250""",
        t=user.tenant_id,
    )


@router.post("/admin/incidents/{id}/resolve")
async def resolve(id: UUID, payload: Resolution, db: Database, user: Staff):
    return await save(
        db,
        """UPDATE driver_shift_events SET resolution=:resolution,resolved_at=now()
        WHERE tenant_id=:t AND event_id=:id AND event_type='INCIDENT' AND resolved_at IS NULL
        RETURNING event_id,resolution,resolved_at""",
        id=id,
        t=user.tenant_id,
        resolution=payload.resolution,
    )


@router.get("/admin/audit")
async def log(db: Database, user: Staff):
    return await rows(
        db,
        """SELECT recorded_at,actor,action FROM operation_audit
        WHERE tenant_id=:t ORDER BY id DESC LIMIT 100""",
        t=user.tenant_id,
    )
