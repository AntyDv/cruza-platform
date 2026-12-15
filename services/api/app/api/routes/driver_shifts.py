from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import audit
from app.core.database import get_db
from app.core.driver_auth import AuthenticatedDriver, get_current_driver
from app.models.driver import Driver, DriverVehicleAssignment
from app.models.driver_shift import DriverShift, DriverShiftEvent
from app.models.sector import Sector
from app.models.vehicle import Vehicle
from app.schemas.driver_shift import (
    DriverShiftRead,
    ShiftEventsSyncRequest,
    ShiftEventsSyncResponse,
)

router = APIRouter(prefix="/driver/shifts", tags=["driver-shifts"])
ACTIVE_SHIFT_STATES = ("ACTIVE", "PAUSED")
EVENT_CLOCK_SKEW = timedelta(minutes=2)


def _shift_read(shift: DriverShift) -> DriverShiftRead:
    return DriverShiftRead(
        id=shift.id,
        driver_id=shift.driver_id,
        vehicle_id=shift.vehicle_id,
        status=shift.status,
        started_at=shift.started_at,
        paused_at=shift.paused_at,
        resumed_at=shift.resumed_at,
        finished_at=shift.finished_at,
    )


@router.get("/active", response_model=DriverShiftRead | None)
async def get_active_shift(
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    shift = await db.scalar(
        select(DriverShift)
        .where(
            DriverShift.driver_id == current.driver.id,
            DriverShift.tenant_id == current.driver.tenant_id,
            DriverShift.status.in_(ACTIVE_SHIFT_STATES),
        )
        .order_by(DriverShift.started_at.desc())
        .limit(1)
    )
    return _shift_read(shift) if shift is not None else None


@router.post("", response_model=DriverShiftRead, status_code=status.HTTP_201_CREATED)
async def start_shift(
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    try:
        driver = await db.scalar(
            select(Driver).where(Driver.id == current.driver.id).with_for_update()
        )
        if driver is None or not driver.is_active:
            raise HTTPException(status_code=401, detail="Driver is inactive")

        existing = await db.scalar(
            select(DriverShift.id)
            .where(
                DriverShift.driver_id == driver.id,
                DriverShift.status.in_(ACTIVE_SHIFT_STATES),
            )
            .limit(1)
        )
        if existing is not None:
            raise HTTPException(
                status_code=409, detail="An active shift already exists"
            )

        assignment = await db.scalar(
            select(DriverVehicleAssignment)
            .join(Vehicle, Vehicle.id == DriverVehicleAssignment.vehicle_id)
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
        if assignment is None:
            raise HTTPException(
                status_code=409,
                detail="An active vehicle assignment is required to start a shift",
            )

        service_id = await db.scalar(
            text("""
            SELECT c.id FROM service_calendar c WHERE c.tenant_id=:t AND c.vehicle_id=:v
            AND NOT c.cancelled AND c.starts_at<=now() AND now()<c.ends_at
            AND NOT EXISTS(SELECT 1 FROM driver_shifts h WHERE h.service_id=c.id)
            ORDER BY c.starts_at LIMIT 1 FOR UPDATE
        """),
            dict(t=driver.tenant_id, v=assignment.vehicle_id),
        )
        await audit(db, driver.tenant_id, driver.id, "START")
        shift = DriverShift(
            service_id=service_id,
            tenant_id=driver.tenant_id,
            driver_id=driver.id,
            vehicle_id=assignment.vehicle_id,
            status="ACTIVE",
            started_at=datetime.now(timezone.utc),
        )
        db.add(shift)
        await db.commit()
        await db.refresh(shift)
        return _shift_read(shift)
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise


async def _owned_shift(
    db: AsyncSession, shift_id: UUID, driver_id: UUID, tenant_id: UUID
) -> DriverShift:
    shift = await db.scalar(
        select(DriverShift)
        .where(
            DriverShift.id == shift_id,
            DriverShift.driver_id == driver_id,
            DriverShift.tenant_id == tenant_id,
        )
        .with_for_update()
    )
    if shift is None:
        raise HTTPException(status_code=404, detail="Shift not found")
    return shift


async def _transition(
    shift_id: UUID,
    current: AuthenticatedDriver,
    db: AsyncSession,
    expected: str,
    target: str,
):
    try:
        shift = await _owned_shift(
            db, shift_id, current.driver.id, current.driver.tenant_id
        )
        if shift.status != expected:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot transition shift from {shift.status} to {target}",
            )
        now = datetime.now(timezone.utc)
        await audit(
            db, shift.tenant_id, current.driver.id, target + " " + str(shift.id)
        )
        shift.status = target
        if target == "PAUSED":
            shift.paused_at = now
            await db.execute(
                text("INSERT INTO shift_pauses(shift_id,paused_at) VALUES (:id,:ts)"),
                dict(id=shift.id, ts=now),
            )
        elif target == "ACTIVE":
            shift.resumed_at = now
            await db.execute(
                text(
                    "UPDATE shift_pauses SET resumed_at=:ts WHERE shift_id=:id AND resumed_at IS NULL"
                ),
                dict(id=shift.id, ts=now),
            )
        elif target == "FINISHED":
            shift.finished_at = now
        await db.commit()
        await db.refresh(shift)
        return _shift_read(shift)
    except HTTPException:
        await db.rollback()
        raise


@router.post("/{shift_id}/pause", response_model=DriverShiftRead)
async def pause_shift(
    shift_id: UUID,
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    return await _transition(shift_id, current, db, "ACTIVE", "PAUSED")


@router.post("/{shift_id}/resume", response_model=DriverShiftRead)
async def resume_shift(
    shift_id: UUID,
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    return await _transition(shift_id, current, db, "PAUSED", "ACTIVE")


@router.post("/{shift_id}/finish", response_model=DriverShiftRead)
async def finish_shift(
    shift_id: UUID,
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    shift = await _owned_shift(
        db, shift_id, current.driver.id, current.driver.tenant_id
    )
    if shift.status not in ACTIVE_SHIFT_STATES:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"Cannot finish shift from {shift.status}",
        )
    shift.status = "FINISHED"
    await audit(db, shift.tenant_id, current.driver.id, "FINISH " + str(shift.id))
    shift.finished_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(shift)
    return _shift_read(shift)


def _event_payload(event) -> dict:
    data = event.model_dump(mode="json", exclude={"event_id"})
    if data.get("stop_id") is None:
        data.pop("stop_id", None)
    return data


@router.post("/{shift_id}/events/sync", response_model=ShiftEventsSyncResponse)
async def sync_shift_events(
    shift_id: UUID,
    payload: ShiftEventsSyncRequest,
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    accepted: list[UUID] = []
    duplicate: list[UUID] = []
    try:
        shift = await _owned_shift(
            db, shift_id, current.driver.id, current.driver.tenant_id
        )
        now = datetime.now(timezone.utc)
        permitted_from = shift.started_at - EVENT_CLOCK_SKEW
        effective_finished_at = shift.finished_at

        pauses = (
            await db.execute(
                text(
                    "SELECT paused_at,resumed_at FROM shift_pauses WHERE shift_id=:id"
                ),
                dict(id=shift.id),
            )
        ).all()
        sector_ids = {
            event.sector_id
            for event in payload.events
            if event.event_type == "SECTOR_CONFIRMED"
        }
        if sector_ids:
            owned_sector_ids = set(
                (
                    await db.scalars(
                        select(Sector.id).where(
                            Sector.id.in_(sector_ids),
                            Sector.tenant_id == shift.tenant_id,
                        )
                    )
                ).all()
            )
            if owned_sector_ids != sector_ids:
                raise HTTPException(
                    status_code=422,
                    detail="A confirmed sector does not belong to this tenant",
                )

        for event in payload.events:
            permitted_until = (
                effective_finished_at + EVENT_CLOCK_SKEW
                if effective_finished_at is not None
                else now + EVENT_CLOCK_SKEW
            )
            if (
                event.recorded_at < permitted_from
                or event.recorded_at > permitted_until
            ):
                raise HTTPException(
                    status_code=422,
                    detail="Event recorded_at is outside the authorized shift interval",
                )
            if accepted or duplicate:
                previous_event = payload.events[len(accepted) + len(duplicate) - 1]
                if event.recorded_at < previous_event.recorded_at:
                    raise HTTPException(
                        status_code=422,
                        detail="Events must be ordered by recorded_at",
                    )

            if event.event_type == "SHIFT_FINISHED":
                if (
                    shift.finished_at is not None
                    and shift.finished_at != event.recorded_at
                ):
                    raise HTTPException(
                        status_code=409,
                        detail="Shift already has a different finish time",
                    )
                existing_finish = await db.scalar(
                    select(DriverShiftEvent.event_id).where(
                        DriverShiftEvent.shift_id == shift.id,
                        DriverShiftEvent.event_type == "SHIFT_FINISHED",
                        DriverShiftEvent.event_id != event.event_id,
                    )
                )
                if existing_finish is not None:
                    raise HTTPException(
                        status_code=409,
                        detail="Shift already has a finish event",
                    )
                effective_finished_at = event.recorded_at

            event_payload = _event_payload(event)
            inserted = await db.scalar(
                pg_insert(DriverShiftEvent)
                .values(
                    event_id=event.event_id,
                    shift_id=shift.id,
                    tenant_id=shift.tenant_id,
                    event_type=event.event_type,
                    recorded_at=event.recorded_at,
                    payload=event_payload,
                )
                .on_conflict_do_nothing(index_elements=["event_id"])
                .returning(DriverShiftEvent.event_id)
            )
            if inserted is not None:
                if event.event_type != "SHIFT_FINISHED" and (
                    (
                        effective_finished_at
                        and event.recorded_at > effective_finished_at
                    )
                    or any(
                        start <= event.recorded_at
                        and (end is None or event.recorded_at < end)
                        for start, end in pauses
                    )
                ):
                    raise HTTPException(
                        409, "La jornada estaba pausada o cerrada en ese momento"
                    )
                if event.event_type == "SECTOR_CONFIRMED" and event.stop_id:
                    completed = await db.scalar(
                        text("""
                      INSERT INTO completed_stops(service_id,stop_id,event_id)
                      SELECT c.id,s.id,:event FROM service_calendar c
                      JOIN route_stops s ON s.route_id=c.route_id JOIN collection_points p ON p.id=s.point_id
                      WHERE c.id=:service AND c.tenant_id=:tenant AND s.id=:stop AND p.sector_id=:sector
                      AND NOT p.is_synthetic AND NOT c.cancelled
                      ON CONFLICT(service_id,stop_id) DO NOTHING RETURNING stop_id
                    """),
                        dict(
                            event=event.event_id,
                            service=shift.service_id,
                            tenant=shift.tenant_id,
                            stop=event.stop_id,
                            sector=event.sector_id,
                        ),
                    )
                    if not completed:
                        raise HTTPException(
                            409, "Parada ya realizada o fuera de la ruta"
                        )
                accepted.append(event.event_id)
                if event.event_type == "SHIFT_FINISHED":
                    shift.status = "FINISHED"
                    shift.finished_at = event.recorded_at
                continue

            existing = await db.get(DriverShiftEvent, event.event_id)
            if (
                existing is None
                or existing.shift_id != shift.id
                or existing.payload != event_payload
            ):
                raise HTTPException(
                    status_code=409,
                    detail=f"Event idempotency conflict for {event.event_id}",
                )
            duplicate.append(event.event_id)
            if event.event_type == "SHIFT_FINISHED" and shift.finished_at is None:
                shift.status = "FINISHED"
                shift.finished_at = event.recorded_at

        if accepted:
            await audit(
                db,
                shift.tenant_id,
                current.driver.id,
                "SYNC " + str(shift.id) + " " + str(len(accepted)),
            )
        await db.commit()
        return ShiftEventsSyncResponse(accepted=accepted, duplicate=duplicate)
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise


@router.get("/history", response_model=list[DriverShiftRead])
async def history(
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    shifts = await db.scalars(
        select(DriverShift)
        .where(
            DriverShift.driver_id == current.driver.id,
            DriverShift.tenant_id == current.driver.tenant_id,
        )
        .order_by(DriverShift.started_at.desc())
        .limit(50)
    )
    return [_shift_read(shift) for shift in shifts]


@router.get("/{shift_id}/stops")
async def stops(
    shift_id: UUID,
    current: AuthenticatedDriver = Depends(get_current_driver),
    db: AsyncSession = Depends(get_db),
):
    shift = await _owned_shift(
        db, shift_id, current.driver.id, current.driver.tenant_id
    )
    return (
        (
            await db.execute(
                text("""
      SELECT s.id,s.sequence,r.name AS route,p.sector_id,x.name AS sector,p.node_type,
        ST_Y(p.location) AS latitude,ST_X(p.location) AS longitude,done.event_id IS NOT NULL AS completed
      FROM service_calendar c JOIN service_routes r ON r.id=c.route_id JOIN route_stops s ON s.route_id=r.id
      JOIN collection_points p ON p.id=s.point_id JOIN sectors x ON x.id=p.sector_id
      LEFT JOIN completed_stops done ON done.service_id=c.id AND done.stop_id=s.id
      WHERE c.tenant_id=:t AND c.id=:service AND x.tenant_id=:t AND NOT c.cancelled
      ORDER BY s.sequence"""),
                dict(t=current.driver.tenant_id, service=shift.service_id),
            )
        )
        .mappings()
        .all()
    )
