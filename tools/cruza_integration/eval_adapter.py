from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

from tools.cruza_optimizer.contracts import validate_scenario as validate_optimizer
from tools.cruza_optimizer.engine import optimize_scenario


class IntegrationError(ValueError):
    pass


def _read_json(path: str | Path) -> dict:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IntegrationError(f"No se pudo leer JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise IntegrationError(f"{path}: se esperaba un objeto JSON.")
    return value


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _close(a: Any, b: Any, tolerance: float = 1e-6) -> bool:
    try:
        return math.isclose(float(a), float(b), rel_tol=0.0, abs_tol=tolerance)
    except (TypeError, ValueError):
        return False


def _scenario_id(base: str, suffix: str) -> str:
    return f"{base[:58]}-{suffix}"


def _load_route_rows(path: Path) -> dict[str, list[str]]:
    routes: dict[str, list[tuple[int, str]]] = {}
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            routes.setdefault(row["vehicle_id"], []).append((int(row["stop_order"]), row["stop_id"]))
    return {
        vehicle_id: [stop_id for _, stop_id in sorted(items)]
        for vehicle_id, items in routes.items()
    }


def _run_sim_ops(config_path: Path, output_root: Path, python_executable: str) -> dict:
    repo_root = Path(__file__).resolve().parents[2]
    cli = repo_root / "tools" / "cruza_sim_ops" / "cli.py"
    command = [
        python_executable, str(cli), "run",
        "--config", str(config_path),
        "--output-root", str(output_root),
    ]
    completed = subprocess.run(
        command,
        cwd=str(cli.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        raise IntegrationError(
            "SIM OPS no pudo ejecutar el escenario "
            f"{config_path.name}.\n{completed.stdout}\n{completed.stderr}"
        )
    start = completed.stdout.find("{")
    if start < 0:
        raise IntegrationError(f"SIM OPS no devolvio JSON de salida: {completed.stdout}")
    try:
        return json.loads(completed.stdout[start:])
    except json.JSONDecodeError as exc:
        raise IntegrationError("La respuesta de SIM OPS no contiene JSON valido.") from exc


def _check_contracts(optimizer: dict, ops: dict) -> tuple[dict, dict]:
    parsed = validate_optimizer(optimizer)
    if parsed["data_class"] != "SIMULATED" or ops.get("data_class") != "SIMULATED":
        raise IntegrationError("EVAL V1 solo admite escenarios SIMULATED en ambos motores.")

    ops_vehicles = {item["vehicle_id"]: item for item in ops.get("vehicles", [])}
    opt_vehicles = parsed["vehicles"]
    if not ops_vehicles or set(ops_vehicles) != set(opt_vehicles):
        raise IntegrationError("La flota de SIM OPS y OPTIMIZER debe contener los mismos vehicle_id.")

    for vehicle_id, opt_vehicle in opt_vehicles.items():
        ops_vehicle = ops_vehicles[vehicle_id]
        if not _close(opt_vehicle["capacity_t"], ops_vehicle.get("capacity_t")):
            raise IntegrationError(f"{vehicle_id}: capacity_t difiere entre OPTIMIZER y SIM OPS.")
        if opt_vehicle["start_location_id"] != ops_vehicle.get("start_location_id"):
            raise IntegrationError(f"{vehicle_id}: la ubicacion de salida difiere entre motores.")
        facilities = {item["facility_id"]: item for item in ops.get("facilities", [])}
        facility_id = ops_vehicle.get("disposal_facility_id")
        if facility_id not in facilities:
            raise IntegrationError(f"{vehicle_id}: disposal_facility_id no existe en SIM OPS.")
        facility_location = facilities[facility_id].get("location_id")
        if opt_vehicle["end_location_id"] != facility_location:
            raise IntegrationError(
                f"{vehicle_id}: end_location_id del optimizador debe ser la ubicacion de descarga {facility_location}."
            )
        duration = opt_vehicle["shift_end_minute"] - opt_vehicle["shift_start_minute"]
        if duration != ops_vehicle.get("shift_minutes"):
            raise IntegrationError(f"{vehicle_id}: duracion de turno difiere entre motores.")
        if opt_vehicle["shift_start_minute"] != 0:
            raise IntegrationError(f"{vehicle_id}: SIM OPS V1 inicia el reloj en cero; shift_start_minute debe ser 0 para comparar justamente.")

    ops_stops = {item["stop_id"]: item for item in ops.get("stops", [])}
    opt_stops = parsed["stops"]
    if not ops_stops or set(ops_stops) != set(opt_stops):
        raise IntegrationError("OPTIMIZER y SIM OPS deben contener exactamente las mismas paradas.")
    for stop_id, opt_stop in opt_stops.items():
        ops_stop = ops_stops[stop_id]
        if opt_stop["location_id"] != ops_stop.get("location_id"):
            raise IntegrationError(f"{stop_id}: location_id difiere entre motores.")
        if not _close(opt_stop["demand_t"], ops_stop.get("demand_t")):
            raise IntegrationError(f"{stop_id}: demand_t difiere entre motores.")
        if not _close(opt_stop["service_minutes"], ops_stop.get("service_minutes")):
            raise IntegrationError(f"{stop_id}: service_minutes difiere entre motores.")

    return parsed, {"vehicles": ops_vehicles, "stops": ops_stops}


def _check_used_legs(parsed: dict, ops: dict, routes: dict[str, list[str]]) -> None:
    ops_travel = {}
    for item in ops.get("travel_times", []):
        key = (item.get("from_location_id"), item.get("to_location_id"))
        ops_travel[key] = item

    for vehicle_id, stop_ids in routes.items():
        vehicle = parsed["vehicles"][vehicle_id]
        previous = vehicle["start_location_id"]
        for stop_id in stop_ids:
            destination = parsed["stops"][stop_id]["location_id"]
            if previous != destination:
                key = (previous, destination)
                opt_leg = parsed["travel"].get(key)
                ops_leg = ops_travel.get(key)
                if opt_leg is None or ops_leg is None:
                    raise IntegrationError(f"Falta el tramo dirigido {previous}->{destination} en uno de los motores.")
                if not _close(opt_leg["travel_minutes"], ops_leg.get("travel_minutes")) or not _close(opt_leg["distance_km"], ops_leg.get("distance_km")):
                    raise IntegrationError(f"El tramo {previous}->{destination} tiene tiempos/distancias distintos entre motores.")
            previous = destination
        destination = vehicle["end_location_id"]
        if previous != destination:
            key = (previous, destination)
            opt_leg = parsed["travel"].get(key)
            ops_leg = ops_travel.get(key)
            if opt_leg is None or ops_leg is None:
                raise IntegrationError(f"Falta el tramo final hacia descarga {previous}->{destination} en uno de los motores.")
            if not _close(opt_leg["travel_minutes"], ops_leg.get("travel_minutes")) or not _close(opt_leg["distance_km"], ops_leg.get("distance_km")):
                raise IntegrationError(f"El tramo final hacia descarga {previous}->{destination} difiere entre motores.")


def _manifest_from_run(result: dict) -> dict:
    output = Path(result["output_dir"])
    manifest_path = output / "run_manifest.json"
    return _read_json(manifest_path)


def _metric_comparison(baseline: dict, optimized: dict) -> dict:
    fields = {
        "total_distance_km": "Distancia total (km)",
        "total_travel_minutes": "Tiempo de viaje (min)",
        "makespan_minutes": "Duracion total (min)",
        "total_queue_wait_minutes": "Espera en cola (min)",
        "total_unload_minutes": "Tiempo de descarga (min)",
        "vehicles_with_overtime": "Vehiculos con horas extra",
    }
    result = {}
    for field, label in fields.items():
        base = float(baseline.get(field, 0) or 0)
        opt = float(optimized.get(field, 0) or 0)
        delta = opt - base
        improvement = ((base - opt) / base * 100.0) if base > 0 else None
        result[field] = {
            "label": label,
            "baseline": round(base, 3),
            "optimized": round(opt, 3),
            "delta_optimized_minus_baseline": round(delta, 3),
            "improvement_pct_lower_is_better": round(improvement, 3) if improvement is not None else None,
        }
    return result


def run_evaluation(
    optimizer_config_path: str | Path,
    ops_config_path: str | Path,
    output_root: str | Path,
    python_executable: str = sys.executable,
) -> dict:
    optimizer_path = Path(optimizer_config_path).resolve()
    ops_path = Path(ops_config_path).resolve()
    output = Path(output_root).resolve()
    output.mkdir(parents=True, exist_ok=True)

    optimizer_config = _read_json(optimizer_path)
    ops_config = _read_json(ops_path)
    parsed, ops_index = _check_contracts(optimizer_config, ops_config)

    optimizer_out = output / "optimizer"
    optimizer_result = optimize_scenario(optimizer_path, optimizer_out)
    optimized_routes = _load_route_rows(optimizer_out / "optimized_routes.csv")
    if not optimized_routes:
        raise IntegrationError("OPTIMIZER no asigno ninguna parada.")
    assigned = [stop_id for ids in optimized_routes.values() for stop_id in ids]
    if len(assigned) != len(set(assigned)) or set(assigned) != set(parsed["stops"]):
        raise IntegrationError("El plan OR-Tools no cubre cada parada exactamente una vez.")

    _check_used_legs(parsed, ops_config, optimized_routes)

    base_config = json.loads(json.dumps(ops_config))
    base_config["scenario_id"] = _scenario_id(ops_config["scenario_id"], "BASE")

    optimized_config = json.loads(json.dumps(ops_config))
    optimized_config["scenario_id"] = _scenario_id(ops_config["scenario_id"], "OPT")
    used_vehicle_ids = set(optimized_routes)
    optimized_config["vehicles"] = [
        vehicle for vehicle in optimized_config["vehicles"]
        if vehicle["vehicle_id"] in used_vehicle_ids
    ]
    optimized_config["routes"] = [
        {"vehicle_id": vehicle_id, "stop_ids": stop_ids}
        for vehicle_id, stop_ids in sorted(optimized_routes.items())
    ]

    inputs_dir = output / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    baseline_config_path = inputs_dir / "scenario_baseline.json"
    optimized_config_path = inputs_dir / "scenario_optimized.json"
    _write_json(baseline_config_path, base_config)
    _write_json(optimized_config_path, optimized_config)

    baseline_result = _run_sim_ops(
        baseline_config_path, output / "sim_ops_baseline", python_executable
    )
    optimized_result = _run_sim_ops(
        optimized_config_path, output / "sim_ops_optimized", python_executable
    )
    baseline_manifest = _manifest_from_run(baseline_result)
    optimized_manifest = _manifest_from_run(optimized_result)

    if not baseline_manifest.get("demand_balance_ok") or not optimized_manifest.get("demand_balance_ok"):
        raise IntegrationError("La simulacion no conserva el balance de demanda.")
    if not _close(baseline_manifest.get("total_demand_t"), optimized_manifest.get("total_demand_t")):
        raise IntegrationError("La demanda total difiere entre baseline y plan optimizado.")
    if not _close(baseline_manifest.get("total_collected_t"), optimized_manifest.get("total_collected_t")):
        raise IntegrationError("La cantidad recolectada difiere entre baseline y plan optimizado.")

    metrics = _metric_comparison(baseline_manifest, optimized_manifest)
    report = {
        "status": "PASS",
        "evaluation_version": "cruza-eval/1.0.0",
        "data_class": "SIMULATED",
        "result_class": "SIMULATED",
        "comparison_type": "BASELINE_ROUTE_VS_ORTOOLS_ROUTE_SAME_SCENARIO",
        "scenario_id": ops_config["scenario_id"],
        "optimizer_run_id": optimizer_result["run_id"],
        "baseline_sim_ops_run_id": baseline_result["run_id"],
        "optimized_sim_ops_run_id": optimized_result["run_id"],
        "total_stops": len(parsed["stops"]),
        "vehicles_in_source_fleet": len(parsed["vehicles"]),
        "vehicles_used_by_optimizer": len(optimized_routes),
        "demand_balance_ok": True,
        "metrics": metrics,
        "limitations": [
            "La comparacion es SIMULATED; no demuestra mejoras en la operacion municipal real.",
            "El baseline es la secuencia incluida en el escenario SIM OPS, no una ruta municipal oficial salvo que su procedencia lo demuestre.",
            "SIM OPS V1 no modela ventanas horarias; estas se consideran solo durante la optimizacion cuando se declaran.",
            "OPTIMIZER V1 no modela viajes multiples ni descargas intermedias.",
            "No se estiman combustible ni costos sin parametros operativos sustentados.",
        ],
        "outputs": {
            "optimizer_dir": str(optimizer_out),
            "baseline_dir": baseline_result["output_dir"],
            "optimized_dir": optimized_result["output_dir"],
        },
    }
    report_path = output / "evaluation_report.json"
    _write_json(report_path, report)

    lines = [
        "# CRUZA EVAL V1 - Comparacion de rutas",
        "",
        "- Estado: PASS",
        "- Clase: SIMULATED",
        f"- Escenario: {ops_config['scenario_id']}",
        f"- Paradas: {len(parsed['stops'])}",
        f"- Vehiculos usados por el optimizador: {len(optimized_routes)} / {len(parsed['vehicles'])}",
        "",
        "| Indicador | Baseline | Optimizada | Variacion optimizada - baseline | Mejora (menor es mejor) |",
        "|---|---:|---:|---:|---:|",
    ]
    for item in metrics.values():
        improvement = item["improvement_pct_lower_is_better"]
        improvement_text = f"{improvement:.3f}%" if improvement is not None else "N/D"
        lines.append(
            f"| {item['label']} | {item['baseline']:.3f} | {item['optimized']:.3f} | "
            f"{item['delta_optimized_minus_baseline']:.3f} | {improvement_text} |"
        )
    lines.extend([
        "",
        "## Interpretacion y limites",
        "",
        "Los resultados son simulados. El baseline corresponde a las rutas suministradas en el escenario; no se etiqueta como ruta oficial sin evidencia documental.",
        "La mejora porcentual compara unicamente los indicadores del escenario virtual y no equivale a ahorro real municipal.",
        "SIM OPS V1 no aplica ventanas horarias; OPTIMIZER puede usarlas al construir la secuencia, pero no se simulan como restricciones operativas.",
        "",
        "## Procedencia",
        "",
        f"- SHA-256 optimizer config: `{_sha256(optimizer_path)}`",
        f"- SHA-256 SIM OPS config: `{_sha256(ops_path)}`",
        f"- SHA-256 optimizer manifest: `{_sha256(optimizer_out / 'optimization_manifest.json')}`",
        f"- Baseline run: `{baseline_result['run_id']}`",
        f"- Optimized run: `{optimized_result['run_id']}`",
    ])
    (output / "evaluation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    manifest = {
        "evaluation_version": "cruza-eval/1.0.0",
        "status": "PASS",
        "data_class": "SIMULATED",
        "created_by": "CRUZA EVAL V1",
        "input_sha256": {
            "optimizer_config": _sha256(optimizer_path),
            "sim_ops_config": _sha256(ops_path),
        },
        "runs": {
            "optimizer": optimizer_result["run_id"],
            "baseline_sim_ops": baseline_result["run_id"],
            "optimized_sim_ops": optimized_result["run_id"],
        },
        "report": report_path.name,
    }
    _write_json(output / "evaluation_manifest.json", manifest)
    return {**report, "output_dir": str(output), "report": str(report_path)}