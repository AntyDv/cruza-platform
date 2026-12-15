from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import simpy

if __package__:
    from .contracts import GENERATOR_VERSION, validate_scenario
else:
    from contracts import GENERATOR_VERSION, validate_scenario


Q = Decimal("0.000001")


def _canonical(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def run_simulation(config_path: str | Path, output_root: str | Path) -> dict:
    config_path = Path(config_path)
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    parsed = validate_scenario(config)

    config_hash = hashlib.sha256(_canonical(config).encode("utf-8")).hexdigest()
    run_hash = hashlib.sha256(
        f"{config_hash}|{parsed['seed']}|{GENERATOR_VERSION}".encode("utf-8")
    ).hexdigest()
    run_id = f"{parsed['scenario_id']}-{run_hash[:12]}"

    env = simpy.Environment()
    facility_resources = {
        facility_id: simpy.Resource(env, capacity=data["unloading_bays"])
        for facility_id, data in parsed["facilities"].items()
    }
    facility_stats = {
        facility_id: {
            "facility_id": facility_id,
            "unload_count": 0,
            "queue_wait_minutes": 0.0,
            "unload_minutes": 0.0,
            "max_queue": 0,
        }
        for facility_id in parsed["facilities"]
    }

    event_rows: list[dict] = []
    stop_rows: dict[str, dict] = {}
    vehicle_rows: dict[str, dict] = {}

    def record(event_type: str, vehicle_id: str, location_id: str, **details: Any) -> None:
        event_rows.append({
            "time_minute": round(float(env.now), 3),
            "event_type": event_type,
            "vehicle_id": vehicle_id,
            "location_id": location_id,
            **details,
        })

    def travel(vehicle_id: str, origin: str, destination: str, metrics: dict):
        if origin == destination:
            return
        leg = parsed["travel"][(origin, destination)]
        minutes = float(leg["travel_minutes"])
        distance = float(leg["distance_km"])
        record(
            "TRAVEL_START", vehicle_id, origin,
            destination_id=destination,
            travel_minutes=minutes,
            distance_km=distance,
        )
        yield env.timeout(minutes)
        metrics["travel_minutes"] += minutes
        metrics["distance_km"] += distance
        record(
            "TRAVEL_END", vehicle_id, destination,
            origin_id=origin,
            travel_minutes=minutes,
            distance_km=distance,
        )

    def unload(vehicle_id: str, facility_id: str, load: Decimal, metrics: dict):
        facility = parsed["facilities"][facility_id]
        resource = facility_resources[facility_id]
        stats = facility_stats[facility_id]
        location = facility["location_id"]

        stats["max_queue"] = max(stats["max_queue"], len(resource.queue))
        queue_start = env.now
        with resource.request() as request:
            yield request
            wait = float(env.now - queue_start)
            stats["queue_wait_minutes"] += wait
            metrics["queue_wait_minutes"] += wait
            if wait > 0:
                record(
                    "FACILITY_QUEUE_WAIT", vehicle_id, location,
                    facility_id=facility_id,
                    wait_minutes=round(wait, 3),
                )

            duration = float(facility["unload_minutes"])
            record(
                "UNLOAD_START", vehicle_id, location,
                facility_id=facility_id,
                load_t=round(float(load), 6),
                unload_minutes=duration,
            )
            yield env.timeout(duration)
            stats["unload_count"] += 1
            stats["unload_minutes"] += duration
            metrics["unload_minutes"] += duration
            metrics["unload_count"] += 1
            record(
                "UNLOAD_END", vehicle_id, location,
                facility_id=facility_id,
                unloaded_t=round(float(load), 6),
            )

    def vehicle_process(vehicle_id: str):
        vehicle = parsed["vehicles"][vehicle_id]
        route = parsed["routes"][vehicle_id]
        facility_id = vehicle["disposal_facility_id"]
        facility_location = parsed["facilities"][facility_id]["location_id"]
        depot = vehicle["start_location_id"]
        capacity = vehicle["capacity_t"]

        metrics = {
            "vehicle_id": vehicle_id,
            "capacity_t": float(capacity),
            "collected_t": Decimal("0"),
            "peak_load_t": Decimal("0"),
            "travel_minutes": 0.0,
            "service_minutes": 0.0,
            "queue_wait_minutes": 0.0,
            "unload_minutes": 0.0,
            "distance_km": 0.0,
            "unload_count": 0,
            "start_minute": float(env.now),
            "finish_minute": None,
            "status": "RUNNING",
        }
        load = Decimal("0")
        current_location = depot

        record("SHIFT_START", vehicle_id, depot, capacity_t=float(capacity))

        for stop_id in route:
            stop = parsed["stops"][stop_id]
            stop_location = stop["location_id"]
            demand = stop["demand_t"]

            # Unload before departure if the next stop would exceed vehicle capacity.
            if load + demand > capacity:
                yield from travel(vehicle_id, current_location, facility_location, metrics)
                current_location = facility_location
                yield from unload(vehicle_id, facility_id, load, metrics)
                load = Decimal("0")

            yield from travel(vehicle_id, current_location, stop_location, metrics)
            current_location = stop_location

            arrival = float(env.now)
            record("STOP_ARRIVAL", vehicle_id, stop_location, stop_id=stop_id)
            service_duration = float(stop["service_minutes"])
            record(
                "SERVICE_START", vehicle_id, stop_location,
                stop_id=stop_id,
                demand_t=float(demand),
                service_minutes=service_duration,
            )
            yield env.timeout(service_duration)

            load += demand
            metrics["collected_t"] += demand
            metrics["peak_load_t"] = max(metrics["peak_load_t"], load)
            metrics["service_minutes"] += service_duration

            stop_rows[stop_id] = {
                "stop_id": stop_id,
                "vehicle_id": vehicle_id,
                "arrival_minute": round(arrival, 3),
                "service_start_minute": round(arrival, 3),
                "service_end_minute": round(float(env.now), 3),
                "demand_t": format(demand, "f"),
                "collected_t": format(demand, "f"),
                "data_class": "SIMULATED",
            }
            record(
                "COLLECTION_COMPLETE", vehicle_id, stop_location,
                stop_id=stop_id,
                collected_t=float(demand),
                vehicle_load_t=float(load),
            )

        # Dispose of the final load, then return to the vehicle's starting depot.
        if load > 0:
            yield from travel(vehicle_id, current_location, facility_location, metrics)
            current_location = facility_location
            yield from unload(vehicle_id, facility_id, load, metrics)
            load = Decimal("0")

        yield from travel(vehicle_id, current_location, depot, metrics)
        metrics["finish_minute"] = float(env.now)
        metrics["status"] = "COMPLETED"
        metrics["overtime_minutes"] = max(
            0.0,
            metrics["finish_minute"] - metrics["start_minute"] - vehicle["shift_minutes"],
        )
        record(
            "SHIFT_COMPLETE", vehicle_id, depot,
            collected_t=float(metrics["collected_t"]),
            finish_minute=round(metrics["finish_minute"], 3),
            overtime_minutes=round(metrics["overtime_minutes"], 3),
        )
        vehicle_rows[vehicle_id] = metrics

    for vehicle_id in parsed["vehicles"]:
        env.process(vehicle_process(vehicle_id))

    env.run()

    expected_stops = set(parsed["stops"])
    if set(stop_rows) != expected_stops:
        raise RuntimeError(
            f"Simulacion incompleta: {len(stop_rows)} de {len(expected_stops)} paradas."
        )

    output_dir = Path(output_root) / parsed["scenario_id"] / run_id
    output_dir.mkdir(parents=True, exist_ok=True)

    events_path = output_dir / "events.csv"
    stops_path = output_dir / "stop_results.csv"
    vehicles_path = output_dir / "vehicle_kpis.csv"
    facilities_path = output_dir / "facility_kpis.csv"
    manifest_path = output_dir / "run_manifest.json"

    event_fields = sorted({key for row in event_rows for key in row})
    with events_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=event_fields)
        writer.writeheader()
        writer.writerows(event_rows)

    stop_fields = [
        "stop_id", "vehicle_id", "arrival_minute", "service_start_minute",
        "service_end_minute", "demand_t", "collected_t", "data_class",
    ]
    with stops_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=stop_fields)
        writer.writeheader()
        writer.writerows(stop_rows[key] for key in sorted(stop_rows))

    vehicle_fields = [
        "vehicle_id", "capacity_t", "collected_t", "peak_load_t",
        "travel_minutes", "service_minutes", "queue_wait_minutes",
        "unload_minutes", "distance_km", "unload_count",
        "finish_minute", "overtime_minutes", "status",
    ]
    with vehicles_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=vehicle_fields)
        writer.writeheader()
        for vehicle_id in sorted(vehicle_rows):
            row = vehicle_rows[vehicle_id]
            writer.writerow({
                "vehicle_id": vehicle_id,
                "capacity_t": row["capacity_t"],
                "collected_t": format(row["collected_t"], "f"),
                "peak_load_t": format(row["peak_load_t"], "f"),
                "travel_minutes": round(row["travel_minutes"], 3),
                "service_minutes": round(row["service_minutes"], 3),
                "queue_wait_minutes": round(row["queue_wait_minutes"], 3),
                "unload_minutes": round(row["unload_minutes"], 3),
                "distance_km": round(row["distance_km"], 3),
                "unload_count": row["unload_count"],
                "finish_minute": round(row["finish_minute"], 3),
                "overtime_minutes": round(row["overtime_minutes"], 3),
                "status": row["status"],
            })

    facility_fields = [
        "facility_id", "unload_count", "queue_wait_minutes",
        "unload_minutes", "max_queue",
    ]
    with facilities_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=facility_fields)
        writer.writeheader()
        for facility_id in sorted(facility_stats):
            writer.writerow({
                **facility_stats[facility_id],
                "queue_wait_minutes": round(facility_stats[facility_id]["queue_wait_minutes"], 3),
                "unload_minutes": round(facility_stats[facility_id]["unload_minutes"], 3),
            })

    total_demand = sum((stop["demand_t"] for stop in parsed["stops"].values()), Decimal("0"))
    total_collected = sum(
        (row["collected_t"] for row in vehicle_rows.values()),
        Decimal("0"),
    )
    total_travel = sum(row["travel_minutes"] for row in vehicle_rows.values())
    total_service = sum(row["service_minutes"] for row in vehicle_rows.values())
    total_wait = sum(row["queue_wait_minutes"] for row in vehicle_rows.values())
    total_unload = sum(row["unload_minutes"] for row in vehicle_rows.values())
    total_distance = sum(row["distance_km"] for row in vehicle_rows.values())
    max_finish = max(row["finish_minute"] for row in vehicle_rows.values())
    if max_finish > parsed["max_time_minutes"]:
        raise RuntimeError(
            f"La simulacion excedio el horizonte de "
            f"{parsed['max_time_minutes']} minutos (makespan: {max_finish:.3f})."
        )

    manifest = {
        "scenario_id": parsed["scenario_id"],
        "run_id": run_id,
        "generator_version": GENERATOR_VERSION,
        "engine": "SimPy",
        "engine_version": simpy.__version__,
        "data_class": "SIMULATED",
        "seed": parsed["seed"],
        "max_time_minutes": parsed["max_time_minutes"],
        "config_sha256": config_hash,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "vehicles": len(vehicle_rows),
        "stops": len(stop_rows),
        "facilities": len(facility_stats),
        "total_demand_t": format(total_demand, "f"),
        "total_collected_t": format(total_collected, "f"),
        "demand_balance_ok": total_demand == total_collected,
        "total_travel_minutes": round(total_travel, 3),
        "total_service_minutes": round(total_service, 3),
        "total_queue_wait_minutes": round(total_wait, 3),
        "total_unload_minutes": round(total_unload, 3),
        "total_distance_km": round(total_distance, 3),
        "makespan_minutes": round(max_finish, 3),
        "vehicles_with_overtime": sum(
            1 for row in vehicle_rows.values() if row["overtime_minutes"] > 0
        ),
        "random_perturbation": False,
        "outputs": {
            "events": events_path.name,
            "stops": stops_path.name,
            "vehicles": vehicles_path.name,
            "facilities": facilities_path.name,
        },
        "interpretation": (
            "Simulacion operacional determinista. Los resultados son SIMULADOS; "
            "no son mediciones de campo ni predicciones validadas."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    return {
        "scenario_id": parsed["scenario_id"],
        "run_id": run_id,
        "data_class": "SIMULATED",
        "vehicles": len(vehicle_rows),
        "stops": len(stop_rows),
        "total_collected_t": format(total_collected, "f"),
        "makespan_minutes": round(max_finish, 3),
        "output_dir": str(output_dir.resolve()),
    }