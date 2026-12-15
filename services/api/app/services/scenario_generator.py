import math
import random

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.collection_point import CollectionPoint


def distance_m(lat1, lon1, lat2, lon2):
    radius = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def student_t(rng, df=5):
    chi = rng.gammavariate(df / 2, 2.0)
    value = rng.gauss(0, 1) / math.sqrt(chi / df)
    return value * math.sqrt((df - 2) / df)


async def generate_truth(db: AsyncSession, payload):
    stmt = select(
        CollectionPoint.id,
        CollectionPoint.sector_id,
        CollectionPoint.base_kg,
        func.ST_Y(CollectionPoint.location).label("lat"),
        func.ST_X(CollectionPoint.location).label("lon"),
    ).where(
        CollectionPoint.tenant_id == payload.tenant_id
    ).order_by(CollectionPoint.id)

    result = await db.execute(stmt)

    points = [
        {
            "id": r.id,
            "sector": r.sector_id,
            "base": float(r.base_kg or 0),
            "lat": float(r.lat),
            "lon": float(r.lon),
        }
        for r in result.all()
    ]

    if not points:
        raise ValueError("El distrito no tiene puntos de recolección registrados.")

    invalid = sum(1 for p in points if p["base"] <= 0)

    if invalid:
        raise ValueError(
            f"{invalid} puntos no tienen base_kg positiva. "
            "Calibra su demanda antes de generar escenarios."
        )

    rng = random.Random(payload.seed)
    sectors = list({p["sector"] for p in points})

    # Vecindad espacial para G2. Radio provisional: 250 metros.
    neighbors = {p["id"]: [] for p in points}

    for i, p in enumerate(points):
        for q in points[i + 1:]:
            if distance_m(p["lat"], p["lon"], q["lat"], q["lon"]) <= 250:
                neighbors[p["id"]].append(q["id"])
                neighbors[q["id"]].append(p["id"])

    rho = 0.30
    spatial_corr = 0.35
    regime_sector = rng.choice(sectors) if payload.generator == "G2" else None
    regime_factor = rng.uniform(1.08, 1.12) if regime_sector else 1.0

    sector_state = {s: 0.0 for s in sectors}
    local_previous = {p["id"]: 0.0 for p in points}

    event_dates = set(payload.event_dates)
    rain = payload.rainfall_multipliers

    records = []
    local_event_log = []

    for day_index in range(150):
        current_date = payload.start_date + timedelta(days=day_index)

        # Choque sectorial AR(1).
        for sector in sectors:
            sector_state[sector] = (
                rho * sector_state[sector]
                + rng.gauss(0, payload.sector_sigma)
            )

        local_events = set()

        if payload.generator == "G2":
            local_events = {
                s for s in sectors
                if rng.random() < payload.local_event_probability
            }

            if local_events:
                local_event_log.append({
                    "date": current_date.isoformat(),
                    "sectors": [str(s) for s in local_events],
                })

        local_current = {}

        if payload.generator == "G2":
            for p in points:
                adjacent = neighbors[p["id"]]
                neighbor_mean = (
                    sum(local_previous[n] for n in adjacent) / len(adjacent)
                    if adjacent else 0.0
                )

                independent = payload.sigma * student_t(rng)
                local_current[p["id"]] = (
                    spatial_corr * neighbor_mean
                    + math.sqrt(1 - spatial_corr ** 2) * independent
                )

        for p in points:
            monday = (
                payload.monday_multiplier
                if current_date.weekday() == 0 else 1.0
            )

            event = (
                payload.event_multiplier
                if current_date in event_dates else 1.0
            )

            if payload.generator == "G2" and p["sector"] in local_events:
                event *= payload.event_multiplier

            if payload.generator == "G1":
                rain_factor = rain.get(current_date.isoformat(), 1.0)
                noise = rng.gauss(0, payload.sigma)
            else:
                # Efecto de lluvia rezagado y no lineal.
                lag1 = rain.get(
                    (current_date - timedelta(days=1)).isoformat(), 1.0
                )
                lag2 = rain.get(
                    (current_date - timedelta(days=2)).isoformat(), 1.0
                )
                rain_factor = lag1 * lag2
                noise = local_current[p["id"]]

            regime = (
                regime_factor
                if (
                    payload.generator == "G2"
                    and p["sector"] == regime_sector
                    and day_index >= 75
                )
                else 1.0
            )

            exponent = max(
                -5,
                min(5, sector_state[p["sector"]] + noise)
            )

            demand = (
                p["base"]
                * monday
                * event
                * rain_factor
                * regime
                * math.exp(exponent)
            )

            records.append({
                "point_id": p["id"],
                "demand_date": current_date,
                "kg_true": Decimal(str(round(max(0, demand), 2))),
            })

        if payload.generator == "G2":
            local_previous = local_current

    metadata = {
        "formula": "G1: base*m_dow*m_event*m_rain*exp(s+e)",
        "temporal_partitions": {
            "training": [1, 90],
            "validation": [91, 120],
            "test": [121, 150],
        },
        "rho_sector": rho,
        "sigma": payload.sigma,
        "sector_sigma": payload.sector_sigma,
        "sector_sigma_status": "PROVISIONAL_ENGINEERING_ASSUMPTION",
        "monday_multiplier": payload.monday_multiplier,
        "event_multiplier": payload.event_multiplier,
        "event_dates": [d.isoformat() for d in payload.event_dates],
        "rainfall_multipliers": rain,
        "rainfall_status": "PROVIDED" if rain else "PENDING_NEUTRAL_MULTIPLIER",
        "point_count": len(points),
        "regime_sector": str(regime_sector) if regime_sector else None,
        "regime_multiplier": regime_factor,
        "regime_start_day": 76 if regime_sector else None,
        "student_t_df": 5 if payload.generator == "G2" else None,
        "spatial_radius_m": 250 if payload.generator == "G2" else None,
        "spatial_correlation": spatial_corr if payload.generator == "G2" else None,
        "local_event_probability": (
            payload.local_event_probability
            if payload.generator == "G2" else None
        ),
        "local_events": local_event_log,
        "synthetic": True,
        "use_g2_for_training": False,
    }

    return records, metadata
