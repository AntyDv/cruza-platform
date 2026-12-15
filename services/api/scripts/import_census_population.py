import asyncio
import csv
import uuid
import sys

from decimal import Decimal
from pathlib import Path

from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.database import SessionLocal, engine
from app.models.tenant import Tenant
from app.models.census_block_population import CensusBlockPopulation


CSV_PATH = Path(
    r"D:\TrabajosUNSCH\2026-II\Taller_de_Ing_Sistemas"
    r"\TRABAJO_FINAL\CRUZA_FUENTES_ORIGINALES"
    r"\09_INEI_POBLACION_MANZANAS_2017"
    r"\procesado"
    r"\CRUZA_SRC09_INEI_CPV2017_MANZANAS_NORMALIZADO.csv"
)


async def main():
    if not CSV_PATH.is_file():
        raise FileNotFoundError(
            f"No se encontro el CSV: {CSV_PATH}"
        )

    with CSV_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))

    if not rows:
        raise ValueError("El CSV no contiene registros.")

    async with SessionLocal() as db:
        tenant_result = await db.execute(
            select(Tenant.ubigeo, Tenant.id)
        )

        tenants = {
            ubigeo: tenant_id
            for ubigeo, tenant_id in tenant_result.all()
        }

        payloads = []

        for row in rows:
            ubigeo = str(row["ubigeo"]).strip().zfill(6)

            if ubigeo not in tenants:
                raise ValueError(
                    f"No existe el territorio UBIGEO {ubigeo}"
                )

            population = Decimal(
                str(row["population_factor_sum"])
            )

            if population < 0:
                raise ValueError(
                    f"Poblacion negativa en {row['manzana_id']}"
                )

            payloads.append({
                "id": uuid.uuid4(),
                "tenant_id": tenants[ubigeo],
                "ubigeo": ubigeo,
                "district_name": row["district_name"],
                "census_year": int(row["source_year"]),
                "redatam_district_code": int(
                    row["redatam_district_code"]
                ),
                "manzana_id": row["manzana_id"].strip(),
                "manzana_number": int(
                    row["manzana_number"]
                ),
                "population_factor_sum": population,
                "source_code": row["source_id"],
                "population_measure": row["population_measure"],
                "spatial_status": row["spatial_status"],
                "redatam_manzana_label": (
                    row["redatam_manzana_label"] or None
                ),
            })

        inserted = 0

        for start in range(0, len(payloads), 500):
            batch = payloads[start:start + 500]

            stmt = pg_insert(
                CensusBlockPopulation
            ).values(batch)

            stmt = stmt.on_conflict_do_update(
                constraint=(
                    "uq_census_block_population_tenant_year_manzana"
                ),
                set_={
                    "district_name": stmt.excluded.district_name,
                    "redatam_district_code": (
                        stmt.excluded.redatam_district_code
                    ),
                    "manzana_number": stmt.excluded.manzana_number,
                    "population_factor_sum": (
                        stmt.excluded.population_factor_sum
                    ),
                    "source_code": stmt.excluded.source_code,
                    "population_measure": (
                        stmt.excluded.population_measure
                    ),
                    "spatial_status": stmt.excluded.spatial_status,
                    "redatam_manzana_label": (
                        stmt.excluded.redatam_manzana_label
                    ),
                    "imported_at": func.now(),
                },
            )

            result = await db.execute(stmt)
            inserted += result.rowcount or 0

        await db.commit()

        print("IMPORTACION SRC-09 COMPLETADA")
        print(f"Registros procesados: {len(payloads)}")
        print(f"Registros insertados/actualizados: {inserted}")
        print("Fuente: INEI CPV 2017")
        print("Distritos: 050101, 050110, 050116")

    await engine.dispose()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(
            asyncio.WindowsSelectorEventLoopPolicy()
        )
    asyncio.run(main())
