from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from ortools.constraint_solver import pywrapcp, routing_enums_pb2
import ortools

from .contracts import OPTIMIZER_VERSION, validate_scenario


class OptimizationInfeasibleError(RuntimeError):
    pass


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _minutes(seconds: int | float) -> float:
    return round(float(seconds) / 60.0, 3)


def optimize_scenario(config_path: str | Path, output_root: str | Path) -> dict:
    config_path = Path(config_path)
    raw_text = config_path.read_text(encoding="utf-8-sig")
    config = json.loads(raw_text)
    parsed = validate_scenario(config)

    config_hash = _sha256_text(_canonical(config))
    run_hash = _sha256_text(f"{config_hash}|{OPTIMIZER_VERSION}|{ortools.__version__}")
    run_id = f"{parsed['scenario_id']}-{run_hash[:12]}"

    vehicles = list(parsed["vehicles"].values())
    vehicle_ids = [v["vehicle_id"] for v in vehicles]
    stops = list(parsed["stops"].values())

    # Separate routing nodes preserve distinct stops even when they share a physical location.
    nodes: list[dict] = []
    start_nodes: list[int] = []
    end_nodes: list[int] = []
    for vehicle in vehicles:
        start_nodes.append(len(nodes))
        nodes.append({"kind": "start", "vehicle_id": vehicle["vehicle_id"], "location_id": vehicle["start_location_id"]})
    stop_node_by_id: dict[str, int] = {}
    for stop in stops:
        stop_node_by_id[stop["stop_id"]] = len(nodes)
        nodes.append({"kind": "stop", "stop_id": stop["stop_id"], "location_id": stop["location_id"]})
    for vehicle in vehicles:
        end_nodes.append(len(nodes))
        nodes.append({"kind": "end", "vehicle_id": vehicle["vehicle_id"], "location_id": vehicle["end_location_id"]})

    manager = pywrapcp.RoutingIndexManager(len(nodes), len(vehicles), start_nodes, end_nodes)
    routing = pywrapcp.RoutingModel(manager)

    def leg(origin: str, destination: str) -> dict:
        if origin == destination:
            return {"travel_seconds": 0, "distance_m": 0}
        return parsed["travel"][(origin, destination)]

    def distance_callback(from_index: int, to_index: int) -> int:
        from_node = nodes[manager.IndexToNode(from_index)]
        to_node = nodes[manager.IndexToNode(to_index)]
        return leg(from_node["location_id"], to_node["location_id"])["distance_m"]

    distance_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(distance_callback_index)

    def demand_callback(from_index: int) -> int:
        node = nodes[manager.IndexToNode(from_index)]
        if node["kind"] != "stop":
            return 0
        return parsed["stops"][node["stop_id"]]["demand_units"]

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
    capacities = [v["capacity_units"] for v in vehicles]
    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index, 0, capacities, True, "Capacity"
    )

    def time_callback(from_index: int, to_index: int) -> int:
        from_node = nodes[manager.IndexToNode(from_index)]
        to_node = nodes[manager.IndexToNode(to_index)]
        travel_seconds = leg(from_node["location_id"], to_node["location_id"])["travel_seconds"]
        service_seconds = 0
        if from_node["kind"] == "stop":
            service_seconds = parsed["stops"][from_node["stop_id"]]["service_seconds"]
        return travel_seconds + service_seconds

    time_callback_index = routing.RegisterTransitCallback(time_callback)
    horizon_seconds = max(v["shift_end_minute"] for v in vehicles) * 60
    routing.AddDimension(time_callback_index, horizon_seconds, horizon_seconds, False, "Time")
    time_dimension = routing.GetDimensionOrDie("Time")

    global_start = min(v["shift_start_minute"] for v in vehicles) * 60
    global_end = max(v["shift_end_minute"] for v in vehicles) * 60
    for stop_id, node_index in stop_node_by_id.items():
        stop = parsed["stops"][stop_id]
        if stop["time_window"] is None:
            start_seconds, end_seconds = global_start, global_end
        else:
            start_minute, end_minute = stop["time_window"]
            start_seconds, end_seconds = start_minute * 60, end_minute * 60
        routing_index = manager.NodeToIndex(node_index)
        time_dimension.CumulVar(routing_index).SetRange(start_seconds, end_seconds)

    for vehicle_index, vehicle in enumerate(vehicles):
        start_var = time_dimension.CumulVar(routing.Start(vehicle_index))
        end_var = time_dimension.CumulVar(routing.End(vehicle_index))
        start_seconds = vehicle["shift_start_minute"] * 60
        end_seconds = vehicle["shift_end_minute"] * 60
        start_var.SetRange(start_seconds, start_seconds)
        end_var.SetRange(start_seconds, end_seconds)
        routing.AddVariableMinimizedByFinalizer(start_var)
        routing.AddVariableMinimizedByFinalizer(end_var)

    search = pywrapcp.DefaultRoutingSearchParameters()
    search.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    search.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    search.time_limit.seconds = parsed["time_limit_seconds"]
    search.log_search = False

    solution = routing.SolveWithParameters(search)
    if solution is None:
        raise OptimizationInfeasibleError(
            "OR-Tools no encontro una solucion factible con las capacidades, ventanas y turnos declarados."
        )

    route_rows: list[dict] = []
    vehicle_rows: list[dict] = []
    total_distance_m = 0
    total_travel_seconds = 0
    total_service_seconds = 0
    total_wait_seconds = 0
    total_demand_units = 0
    assigned: list[str] = []

    for vehicle_index, vehicle in enumerate(vehicles):
        vehicle_id = vehicle["vehicle_id"]
        index = routing.Start(vehicle_index)
        previous_location = vehicle["start_location_id"]
        previous_departure_seconds = vehicle["shift_start_minute"] * 60
        route_distance_m = 0
        route_travel_seconds = 0
        route_service_seconds = 0
        route_wait_seconds = 0
        route_demand_units = 0
        load_units = 0
        order = 0

        while not routing.IsEnd(index):
            node = nodes[manager.IndexToNode(index)]
            if node["kind"] == "stop":
                stop = parsed["stops"][node["stop_id"]]
                current_location = stop["location_id"]
                leg_data = leg(previous_location, current_location)
                arrival_seconds = solution.Value(time_dimension.CumulVar(index))
                travel_seconds = leg_data["travel_seconds"]
                wait_seconds = max(0, arrival_seconds - previous_departure_seconds - travel_seconds)
                service_seconds = stop["service_seconds"]
                load_units += stop["demand_units"]
                order += 1
                assigned.append(stop["stop_id"])

                route_rows.append({
                    "run_id": run_id,
                    "vehicle_id": vehicle_id,
                    "stop_order": order,
                    "stop_id": stop["stop_id"],
                    "location_id": current_location,
                    "arrival_minute": _minutes(arrival_seconds),
                    "departure_minute": _minutes(arrival_seconds + service_seconds),
                    "wait_minutes": _minutes(wait_seconds),
                    "travel_from_previous_minutes": _minutes(travel_seconds),
                    "distance_from_previous_km": round(leg_data["distance_m"] / 1000.0, 3),
                    "demand_t": round(float(stop["demand_t"]), 6),
                    "load_after_stop_t": round(load_units / 1_000_000.0, 6),
                    "data_class": parsed["data_class"],
                })

                route_distance_m += leg_data["distance_m"]
                route_travel_seconds += travel_seconds
                route_wait_seconds += wait_seconds
                route_service_seconds += service_seconds
                route_demand_units += stop["demand_units"]
                total_distance_m += leg_data["distance_m"]
                total_travel_seconds += travel_seconds
                total_wait_seconds += wait_seconds
                total_service_seconds += service_seconds
                total_demand_units += stop["demand_units"]
                previous_location = current_location
                previous_departure_seconds = arrival_seconds + service_seconds

            next_index = solution.Value(routing.NextVar(index))
            index = next_index

        end_location = vehicle["end_location_id"]
        final_leg = leg(previous_location, end_location)
        end_seconds = solution.Value(time_dimension.CumulVar(routing.End(vehicle_index)))
        route_distance_m += final_leg["distance_m"]
        route_travel_seconds += final_leg["travel_seconds"]
        total_distance_m += final_leg["distance_m"]
        total_travel_seconds += final_leg["travel_seconds"]
        route_wait_seconds += max(0, end_seconds - previous_departure_seconds - final_leg["travel_seconds"])
        total_wait_seconds += max(0, end_seconds - previous_departure_seconds - final_leg["travel_seconds"])
        route_duration_seconds = end_seconds - vehicle["shift_start_minute"] * 60
        capacity_units = vehicle["capacity_units"]
        utilization = (route_demand_units / capacity_units * 100.0) if capacity_units else 0.0

        vehicle_rows.append({
            "run_id": run_id,
            "vehicle_id": vehicle_id,
            "stops_assigned": order,
            "demand_t": round(route_demand_units / 1_000_000.0, 6),
            "capacity_t": round(float(vehicle["capacity_t"]), 6),
            "capacity_utilization_pct": round(utilization, 2),
            "distance_km": round(route_distance_m / 1000.0, 3),
            "travel_minutes": _minutes(route_travel_seconds),
            "service_minutes": _minutes(route_service_seconds),
            "waiting_minutes": _minutes(route_wait_seconds),
            "duration_minutes": _minutes(route_duration_seconds),
            "shift_start_minute": vehicle["shift_start_minute"],
            "shift_end_minute": vehicle["shift_end_minute"],
            "status": "ASSIGNED" if order else "UNUSED",
            "data_class": parsed["data_class"],
        })

    if sorted(assigned) != sorted(parsed["stops"].keys()):
        raise RuntimeError("Invariante interna incumplida: no todas las paradas fueron asignadas exactamente una vez.")

    output = Path(output_root).resolve()
    output.mkdir(parents=True, exist_ok=True)
    routes_path = output / "optimized_routes.csv"
    vehicles_path = output / "vehicle_metrics.csv"
    summary_path = output / "optimization_summary.json"
    manifest_path = output / "optimization_manifest.json"

    route_fields = [
        "run_id", "vehicle_id", "stop_order", "stop_id", "location_id",
        "arrival_minute", "departure_minute", "wait_minutes",
        "travel_from_previous_minutes", "distance_from_previous_km",
        "demand_t", "load_after_stop_t", "data_class",
    ]
    with routes_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=route_fields)
        writer.writeheader()
        writer.writerows(route_rows)

    vehicle_fields = [
        "run_id", "vehicle_id", "stops_assigned", "demand_t", "capacity_t",
        "capacity_utilization_pct", "distance_km", "travel_minutes",
        "service_minutes", "waiting_minutes", "duration_minutes",
        "shift_start_minute", "shift_end_minute", "status", "data_class",
    ]
    with vehicles_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=vehicle_fields)
        writer.writeheader()
        writer.writerows(vehicle_rows)

    result_class = "SIMULATED" if parsed["data_class"] == "SIMULATED" else "DERIVED"
    summary = {
        "status": "PASS",
        "run_id": run_id,
        "scenario_id": parsed["scenario_id"],
        "data_class": parsed["data_class"],
        "result_class": result_class,
        "objective": "MINIMIZE_TOTAL_ROAD_DISTANCE",
        "total_stops": len(assigned),
        "assigned_stops": len(assigned),
        "unassigned_stops": 0,
        "vehicle_count": len(vehicles),
        "vehicles_used": sum(1 for row in vehicle_rows if row["stops_assigned"] > 0),
        "total_demand_t": round(total_demand_units / 1_000_000.0, 6),
        "total_distance_km": round(total_distance_m / 1000.0, 3),
        "total_travel_minutes": _minutes(total_travel_seconds),
        "total_service_minutes": _minutes(total_service_seconds),
        "total_waiting_minutes": _minutes(total_wait_seconds),
        "solver": "Google OR-Tools RoutingModel",
        "solver_time_limit_seconds": parsed["time_limit_seconds"],
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "optimizer_version": OPTIMIZER_VERSION,
        "run_id": run_id,
        "scenario_id": parsed["scenario_id"],
        "data_class": parsed["data_class"],
        "result_class": result_class,
        "input_sha256": config_hash,
        "ortools_version": ortools.__version__,
        "solver": "RoutingModel",
        "objective": "MINIMIZE_TOTAL_ROAD_DISTANCE",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "outputs": {
            "optimized_routes": routes_path.name,
            "vehicle_metrics": vehicles_path.name,
            "summary": summary_path.name,
        },
        "limitations": [
            "La solucion es la mejor encontrada dentro del limite de busqueda; no se garantiza optimo global.",
            "La distancia y el tiempo dependen de la matriz vial de entrada y su procedencia.",
            "V1 resuelve una salida por vehiculo; no modela viajes multiples ni descargas intermedias.",
            "No calcula ahorro de combustible ni costo sin datos operativos verificables.",
        ],
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {**summary, "output_dir": str(output), "manifest": str(manifest_path)}