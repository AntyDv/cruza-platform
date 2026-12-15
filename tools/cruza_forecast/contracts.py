from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

REQUIRED_COLUMNS = {
    "series_id", "step", "value", "scenario_id", "seed",
    "generator_family", "generator_version", "data_class",
}


class ForecastContractError(ValueError):
    pass


@dataclass(frozen=True)
class SeriesPoint:
    series_id: str
    step: int
    value: float
    scenario_id: str
    seed: str
    generator_family: str
    generator_version: str
    data_class: str


def load_dataset(path: str | Path) -> list[SeriesPoint]:
    path = Path(path)
    if not path.is_file():
        raise ForecastContractError(f"No existe el dataset: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or [])
        missing = sorted(REQUIRED_COLUMNS - columns)
        if missing:
            raise ForecastContractError(
                "Faltan columnas obligatorias: " + ", ".join(missing)
            )

        rows: list[SeriesPoint] = []
        seen: set[tuple[str, int]] = set()
        for line_number, row in enumerate(reader, start=2):
            try:
                series_id = str(row["series_id"]).strip()
                step = int(row["step"])
                value = float(row["value"])
                scenario_id = str(row["scenario_id"]).strip()
                seed = str(row["seed"]).strip()
                family = str(row["generator_family"]).strip()
                version = str(row["generator_version"]).strip()
                data_class = str(row["data_class"]).strip().upper()
            except (TypeError, ValueError) as exc:
                raise ForecastContractError(
                    f"Fila {line_number}: step/value no numericos o faltantes."
                ) from exc

            if not all((series_id, scenario_id, seed, family, version)):
                raise ForecastContractError(
                    f"Fila {line_number}: metadatos obligatorios vacios."
                )
            if step < 0:
                raise ForecastContractError(f"Fila {line_number}: step negativo.")
            if value < 0:
                raise ForecastContractError(
                    f"Fila {line_number}: la generacion no puede ser negativa."
                )
            if data_class != "SIMULATED":
                raise ForecastContractError(
                    f"Fila {line_number}: CRUZA FORECAST V1 solo admite SIMULATED; "
                    f"recibido {data_class!r}. No mezclar datos oficiales/observados."
                )

            key = (series_id, step)
            if key in seen:
                raise ForecastContractError(
                    f"Fila {line_number}: duplicado series_id={series_id}, step={step}."
                )
            seen.add(key)
            rows.append(SeriesPoint(
                series_id, step, value, scenario_id, seed,
                family, version, data_class
            ))

    if not rows:
        raise ForecastContractError("El dataset esta vacio.")
    return rows


def validate_g1_g2(g1: list[SeriesPoint], g2: list[SeriesPoint]) -> None:
    def metadata(rows):
        return {
            "scenario_ids": {r.scenario_id for r in rows},
            "seeds": {r.seed for r in rows},
            "families": {r.generator_family for r in rows},
            "versions": {r.generator_version for r in rows},
            "series": {r.series_id for r in rows},
        }

    a, b = metadata(g1), metadata(g2)
    if len(a["scenario_ids"]) != 1 or len(b["scenario_ids"]) != 1:
        raise ForecastContractError("Cada dataset debe representar un solo scenario_id.")
    if a["scenario_ids"] == b["scenario_ids"]:
        raise ForecastContractError("G1 y G2 deben tener scenario_id distintos.")
    if a["seeds"] == b["seeds"]:
        raise ForecastContractError("G1 y G2 deben usar semillas independientes.")

    if a["series"] != b["series"]:
        raise ForecastContractError(
            "G1 y G2 deben compartir los mismos series_id para evaluacion pareada."
        )