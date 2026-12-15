from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from tools.cruza_forecast.contracts import ForecastContractError, load_dataset, validate_g1_g2

CORE_COLUMNS = {
    "scenario_id", "run_id", "seed", "generator_version", "data_class",
    "date", "day_index", "spatial_unit_id", "quantity", "unit",
    "temporal_weight", "spatial_weight",
}


class IntegrationContractError(ValueError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_core_run(run_dir: str | Path) -> tuple[dict, dict, list[dict], dict]:
    root = Path(run_dir)
    manifest_path = root / "run_manifest.json"
    config_path = root / "scenario_config.json"
    demand_path = root / "virtual_demand.csv"

    for path in (manifest_path, config_path, demand_path):
        if not path.is_file():
            raise IntegrationContractError(
                f"Run SIM CORE incompleto; falta {path.name}: {root}"
            )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))

    if manifest.get("data_class") != "SIMULATED":
        raise IntegrationContractError("El manifest SIM CORE no declara SIMULATED.")
    if config.get("data_class") != "SIMULATED":
        raise IntegrationContractError("La configuracion SIM CORE no declara SIMULATED.")
    if manifest.get("scenario_id") != config.get("scenario_id"):
        raise IntegrationContractError("scenario_id no coincide entre manifest y config.")
    if manifest.get("seed") != config.get("seed"):
        raise IntegrationContractError("seed no coincide entre manifest y config.")
    if manifest.get("generator_version") != "cruza-sim-core/1.0.0":
        raise IntegrationContractError(
            f"Version SIM CORE no soportada: {manifest.get('generator_version')!r}"
        )

    with demand_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = sorted(CORE_COLUMNS - set(reader.fieldnames or []))
        if missing:
            raise IntegrationContractError(
                "virtual_demand.csv no cumple el contrato SIM CORE: "
                + ", ".join(missing)
            )
        rows = list(reader)

    if not rows:
        raise IntegrationContractError("virtual_demand.csv esta vacio.")

    for index, row in enumerate(rows, start=2):
        if row["data_class"] != "SIMULATED":
            raise IntegrationContractError(f"Fila {index}: data_class distinto de SIMULATED.")
        if row["scenario_id"] != manifest["scenario_id"]:
            raise IntegrationContractError(f"Fila {index}: scenario_id no coincide.")
        if row["seed"] != str(manifest["seed"]):
            raise IntegrationContractError(f"Fila {index}: seed no coincide.")
        if row["generator_version"] != manifest["generator_version"]:
            raise IntegrationContractError(f"Fila {index}: generator_version no coincide.")
        if row["unit"].strip().lower() not in {"t", "ton", "tonelada", "toneladas"}:
            raise IntegrationContractError(
                f"Fila {index}: unidad {row['unit']!r}; FORECAST->SIM OPS V1 requiere toneladas (t)."
            )

    return manifest, config, rows, {
        "manifest_sha256": sha256(manifest_path),
        "config_sha256": sha256(config_path),
        "demand_sha256": sha256(demand_path),
        "run_dir": str(root.resolve()),
    }


def convert_run(run_dir: str | Path, output_csv: str | Path) -> dict:
    manifest, config, rows, hashes = read_core_run(run_dir)
    seen = set()
    output = []

    for index, row in enumerate(rows, start=2):
        try:
            series_id = row["spatial_unit_id"].strip()
            step = int(row["day_index"])
            value = float(row["quantity"])
        except (ValueError, TypeError) as exc:
            raise IntegrationContractError(
                f"Fila {index}: day_index/quantity no validos."
            ) from exc
        if not series_id:
            raise IntegrationContractError(f"Fila {index}: spatial_unit_id vacio.")
        if step < 0 or value < 0:
            raise IntegrationContractError(f"Fila {index}: step/quantity negativos.")
        key = (series_id, step)
        if key in seen:
            raise IntegrationContractError(
                f"Fila {index}: unidad espacial y dia duplicados: {key}."
            )
        seen.add(key)
        output.append({
            "series_id": series_id,
            "step": step,
            "value": value,
            "scenario_id": manifest["scenario_id"],
            "seed": str(manifest["seed"]),
            "generator_family": manifest["generator_version"],
            "generator_version": manifest["generator_version"],
            "data_class": "SIMULATED",
        })

    output_path = Path(output_csv)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "series_id", "step", "value", "scenario_id", "seed",
        "generator_family", "generator_version", "data_class",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(output)

    # Run through Forecast's own strict CSV contract.
    parsed = load_dataset(output_path)
    days_by_series = {}
    for point in parsed:
        days_by_series.setdefault(point.series_id, []).append(point.step)

    return {
        "scenario_id": manifest["scenario_id"],
        "seed": manifest["seed"],
        "generator_version": manifest["generator_version"],
        "records": len(parsed),
        "series_count": len(days_by_series),
        "min_days_per_series": min(map(len, days_by_series.values())),
        "max_days_per_series": max(map(len, days_by_series.values())),
        "unit": "t",
        "data_class": "SIMULATED",
        "output_csv": str(output_path.resolve()),
        "source_hashes": hashes,
    }


def prepare_pair(g1_run: str | Path, g2_run: str | Path, output_dir: str | Path) -> dict:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    g1_path, g2_path = out / "G1_train.csv", out / "G2_independent.csv"
    g1 = convert_run(g1_run, g1_path)
    g2 = convert_run(g2_run, g2_path)

    if g1["scenario_id"] == g2["scenario_id"]:
        raise IntegrationContractError("G1 y G2 deben ser escenarios SIM CORE distintos.")
    if str(g1["seed"]) == str(g2["seed"]):
        raise IntegrationContractError("G1 y G2 deben tener semillas distintas.")
    if g1["generator_version"] != g2["generator_version"]:
        raise IntegrationContractError("G1 y G2 deben usar la misma version de SIM CORE.")
    if g1["min_days_per_series"] < 4:
        raise IntegrationContractError(
            "G1 requiere al menos 4 dias por unidad espacial para ajustar tendencia."
        )
    if g2["min_days_per_series"] < 5:
        raise IntegrationContractError(
            "G2 requiere al menos 5 dias por unidad espacial para holdout temporal."
        )

    # Forecast validates independent scenario IDs/seeds and identical spatial series.
    from tools.cruza_forecast.contracts import load_dataset, validate_g1_g2
    rows1, rows2 = load_dataset(g1_path), load_dataset(g2_path)
    validate_g1_g2(rows1, rows2)

    manifest = {
        "integration_version": "1.0.0",
        "data_class": "SIMULATED",
        "forecast_input_contract": "cruza-forecast/1.0.0",
        "g1": g1,
        "g2": g2,
        "independence_basis": (
            "Dos ejecuciones SIM CORE separadas, con scenario_id y seed distintos. "
            "SIM CORE V1 es determinista y random_perturbation=false; la semilla se "
            "registra pero no introduce ruido aleatorio. G1/G2 comparan escenarios "
            "configurados por separado, no observaciones municipales reales."
        ),
    }
    (out / "integration_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest