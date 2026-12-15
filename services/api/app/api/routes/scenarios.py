from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import staff
from app.core.database import get_db
from app.models.scenario import DemandTruth, SimScenario
from app.models.tenant import Tenant
from app.schemas.scenario import (
    DemandTruthRead,
    ScenarioCreate,
    ScenarioCreated,
    ScenarioRead,
)
from app.services.scenario_generator import generate_truth

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


@router.post("", response_model=ScenarioCreated, status_code=201)
async def create_scenario(
    payload: ScenarioCreate,
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    tenant = await db.get(Tenant, payload.tenant_id)

    if tenant is None or tenant.id != user.tenant_id:
        raise HTTPException(404, "Territory not found")

    try:
        records, metadata = await generate_truth(db, payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    scenario = SimScenario(
        tenant_id=payload.tenant_id,
        generator=payload.generator,
        seed=payload.seed,
        split=("FULL_150" if payload.generator == "G1" else "ROBUSTNESS_150"),
        start_date=payload.start_date,
        days=150,
        params_json={
            **payload.model_dump(mode="json"),
            **metadata,
        },
    )

    try:
        db.add(scenario)
        await db.flush()

        db.add_all(
            [
                DemandTruth(
                    scenario_id=scenario.id,
                    tenant_id=payload.tenant_id,
                    point_id=row["point_id"],
                    demand_date=row["demand_date"],
                    kg_true=row["kg_true"],
                    is_synthetic=True,
                )
                for row in records
            ]
        )

        await db.commit()
        await db.refresh(scenario)

    except Exception:
        await db.rollback()
        raise

    response = ScenarioRead.model_validate(scenario).model_dump()
    response["demand_records"] = len(records)

    return response


@router.get("", response_model=list[ScenarioRead])
async def list_scenarios(
    tenant_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    stmt = select(SimScenario).where(SimScenario.tenant_id == user.tenant_id)

    if tenant_id:
        stmt = stmt.where(SimScenario.tenant_id == tenant_id)

    result = await db.scalars(stmt.order_by(SimScenario.created_at.desc()).limit(limit))

    return list(result.all())


@router.get("/{scenario_id}/truth", response_model=list[DemandTruthRead])
async def get_scenario_truth(
    scenario_id: UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=2000),
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    scenario = await db.get(SimScenario, scenario_id)

    if scenario is None or scenario.tenant_id != user.tenant_id:
        raise HTTPException(404, "Scenario not found")

    result = await db.scalars(
        select(DemandTruth)
        .where(
            DemandTruth.scenario_id == scenario_id,
            DemandTruth.tenant_id == user.tenant_id,
        )
        .order_by(DemandTruth.demand_date, DemandTruth.point_id)
        .offset(offset)
        .limit(limit)
    )

    return list(result.all())
