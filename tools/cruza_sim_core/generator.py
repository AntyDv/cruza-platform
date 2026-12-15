from __future__ import annotations

import csv
import hashlib
import json
from datetime import timedelta, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

if __package__:
    from .contracts import GENERATOR_VERSION, validate_scenario, ScenarioValidationError
else:
    from contracts import GENERATOR_VERSION, validate_scenario, ScenarioValidationError

QUANTUM = Decimal("0.000001")


def canonical_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def build_rows(config: dict) -> list[dict]:
    parsed = validate_scenario(config)
    rows = []

    for day_index, temporal_weight, _ in parsed["temporal"]:
        current_date = parsed["start_date"] + timedelta(days=day_index)

        for unit_id, spatial_weight, _ in parsed["spatial"]:
            quantity = (
                parsed["total_quantity"] * temporal_weight * spatial_weight
            ).quantize(QUANTUM, rounding=ROUND_HALF_UP)

            rows.append({
                "scenario_id": parsed["scenario_id"],
                "run_id": "",
                "seed": parsed["seed"],
                "generator_version": GENERATOR_VERSION,
                "data_class": "SIMULATED",
                "date": current_date.isoformat(),
                "day_index": day_index,
                "spatial_unit_id": unit_id,
                "quantity": format(quantity, "f"),
                "unit": parsed["unit"],
                "temporal_weight": format(temporal_weight, "f"),
                "spatial_weight": format(spatial_weight, "f"),
            })

    if not rows:
        raise ScenarioValidationError("El escenario no produjo registros.")

    target = parsed["total_quantity"].quantize(QUANTUM, rounding=ROUND_HALF_UP)
    current = sum((Decimal(row["quantity"]) for row in rows), Decimal("0"))
    residual = target - current
    last_quantity = Decimal(rows[-1]["quantity"]) + residual
    if last_quantity < 0:
        raise ScenarioValidationError("El ajuste de redondeo produjo una cantidad negativa.")
    rows[-1]["quantity"] = format(last_quantity, "f")

    return rows


def run_scenario(config_path: str | Path, output_root: str | Path) -> dict:
    config_path = Path(config_path)
    raw_bytes = config_path.read_bytes()
    config = json.loads(raw_bytes.decode("utf-8-sig"))
    parsed = validate_scenario(config)

    config_hash = hashlib.sha256(
        canonical_json(config).encode("utf-8")
    ).hexdigest()
    run_hash = hashlib.sha256(
        f"{config_hash}|{parsed['seed']}|{GENERATOR_VERSION}".encode("utf-8")
    ).hexdigest()
    run_id = f"{parsed['scenario_id']}-{run_hash[:12]}"

    rows = build_rows(config)
    for row in rows:
        row["run_id"] = run_id

    output_dir = Path(output_root) / parsed["scenario_id"] / run_id
    output_dir.mkdir(parents=True, exist_ok=True)

    config_out = output_dir / "scenario_config.json"
    csv_out = output_dir / "virtual_demand.csv"
    manifest_out = output_dir / "run_manifest.json"

    config_out.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    fieldnames = [
        "scenario_id", "run_id", "seed", "generator_version", "data_class",
        "date", "day_index", "spatial_unit_id", "quantity", "unit",
        "temporal_weight", "spatial_weight",
    ]
    with csv_out.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    total = sum((Decimal(row["quantity"]) for row in rows), Decimal("0"))
    manifest = {
        "scenario_id": parsed["scenario_id"],
        "run_id": run_id,
        "generator_version": GENERATOR_VERSION,
        "data_class": "SIMULATED",
        "seed": parsed["seed"],
        "config_sha256": config_hash,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "records": len(rows),
        "spatial_units": len(parsed["spatial"]),
        "days": parsed["days"],
        "total_quantity": format(total, "f"),
        "unit": parsed["unit"],
        "random_perturbation": False,
        "note": (
            "Distribucion determinista basada exclusivamente en pesos explicitos "
            "y aprobados. No representa demanda observada ni una prediccion validada."
        ),
        "outputs": {
            "config": config_out.name,
            "demand": csv_out.name,
        },
    }
    manifest_out.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    return {
        "scenario_id": parsed["scenario_id"],
        "run_id": run_id,
        "records": len(rows),
        "total_quantity": format(total, "f"),
        "unit": parsed["unit"],
        "output_dir": str(output_dir.resolve()),
        "data_class": "SIMULATED",
    }