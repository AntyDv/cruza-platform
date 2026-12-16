from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.routes.municipal import require, rows
from app.core.access import Database

router = APIRouter(prefix="/public", tags=["neighbors"])


@router.get("/municipalities")
async def municipalities(db: Database):
    return await rows(
        db,
        """SELECT name,ubigeo FROM tenants t WHERE EXISTS
          (SELECT 1 FROM sectors s WHERE s.tenant_id=t.id) ORDER BY name""",
    )


@router.get("/sectors")
async def public_sectors(db: Database, ubigeo: str = Query(pattern=r"^\d{6}$")):
    return await rows(
        db,
        """SELECT s.id,s.name FROM sectors s JOIN tenants t ON t.id=s.tenant_id
         WHERE t.ubigeo=:u ORDER BY s.name""",
        u=ubigeo,
    )


class Location(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


@router.post("/locate")
async def locate(point: Location, db: Database):
    # Coordinates stay out of URLs, access logs and persistent storage.
    return await rows(
        db,
        """SELECT s.id,s.name,t.ubigeo,t.name AS municipality
         FROM sectors s JOIN tenants t ON t.id=s.tenant_id
         WHERE ST_Covers(s.geom,ST_SetSRID(ST_MakePoint(:longitude,:latitude),4326))
         ORDER BY t.name,s.name""",
        **point.model_dump(),
    )


@router.get("/sectors/{id}/service")
async def service(id: UUID, db: Database):
    sector = await require(
        db,
        """SELECT s.name,t.name AS municipality,t.config_json->>'contact' AS contact
          FROM sectors s JOIN tenants t ON t.id=s.tenant_id WHERE s.id=:id""",
        id=id,
    )
    services = await rows(
        db,
        """SELECT c.starts_at,c.ends_at,
        CASE WHEN count(*)=count(done.event_id) THEN 'SERVED'
          WHEN h.status='FINISHED' THEN 'ENDED'
          WHEN h.status='ACTIVE' THEN 'IN_PROGRESS'
          WHEN h.status='PAUSED' THEN 'PAUSED' WHEN c.ends_at<=now() THEN 'UNCONFIRMED' ELSE 'SCHEDULED' END AS status,
        CASE WHEN w.latest>now() AND h.finished_at IS NULL AND count(*)>count(done.event_id)
        THEN json_build_object('earliest',w.earliest,'latest',w.latest,'data_class','OFFICIAL_ESTIMATED') END AS estimate
        FROM service_calendar c JOIN route_stops s ON s.route_id=c.route_id
        JOIN collection_points p ON p.id=s.point_id AND p.tenant_id=c.tenant_id
        JOIN vehicles v ON v.id=c.vehicle_id AND v.data_class='OBSERVED'
        LEFT JOIN driver_shifts h ON h.service_id=c.id
        LEFT JOIN completed_stops done ON done.service_id=c.id AND done.stop_id=s.id
        LEFT JOIN service_windows w ON w.service_id=c.id AND w.sector_id=p.sector_id
        WHERE p.sector_id=:id AND NOT p.is_synthetic AND NOT c.cancelled
        AND c.ends_at>=date_trunc('day',now(),'America/Lima')
        GROUP BY c.id,h.status,h.finished_at,w.earliest,w.latest ORDER BY c.starts_at LIMIT 30""",
        id=id,
    )
    notices = await rows(
        db,
        """SELECT id,message,published_at,expires_at FROM public_notices
        WHERE sector_id=:id AND expires_at>now() AND withdrawn_at IS NULL ORDER BY published_at DESC LIMIT 20""",
        id=id,
    )
    return dict(**sector, services=services, notices=notices)
