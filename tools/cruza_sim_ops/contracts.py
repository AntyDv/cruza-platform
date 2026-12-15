from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from typing import Any

GENERATOR_VERSION = "cruza-sim-ops/1.0.0"
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")


class ScenarioValidationError(ValueError):
    pass


def _text(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ScenarioValidationError(f"{path}: campo obligatorio.")
    value = value.strip()
    if not ID_RE.fullmatch(value):
        raise ScenarioValidationError(f"{path}: formato no valido.")
    return value


def _decimal(value: Any, path: str, minimum: Decimal = Decimal("0")) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ScenarioValidationError(f"{path}: debe ser un numero valido.")
    if not number.is_finite() or number < minimum:
        raise ScenarioValidationError(f"{path}: valor no valido; minimo {minimum}.")
    return number


def _positive_int(value: Any, path: str, maximum: int = 100000) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > maximum:
        raise ScenarioValidationError(f"{path}: debe ser entero entre 1 y {maximum}.")
    return value


def _evidence(value: Any, path: str) -> None:
    if not isinstance(value, dict):
        raise ScenarioValidationError(f"{path}: falta la procedencia del parametro.")

    origin_type = value.get("origin_type")
    if origin_type not in {"SOURCE", "HYPOTHESIS"}:
        raise ScenarioValidationError(f"{path}.origin_type: use SOURCE o HYPOTHESIS.")

    for field in ("justification", "owner", "approved_by", "approved_at"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            raise ScenarioValidationError(f"{path}.{field}: campo obligatorio.")

    if value.get("approved") is not True:
        raise ScenarioValidationError(f"{path}.approved: el parametro debe estar aprobado.")

    reference_field = "origin_ref" if origin_type == "SOURCE" else "approval_ref"
    if not isinstance(value.get(reference_field), str) or not value[reference_field].strip():
        raise ScenarioValidationError(f"{path}.{reference_field}: referencia obligatoria.")


def validate_scenario(config: Any) -> dict:
    if not isinstance(config, dict):
        raise ScenarioValidationError("La configuracion debe ser un objeto JSON.")

    scenario_id = _text(config.get("scenario_id"), "scenario_id")
    if config.get("data_class") != "SIMULATED":
        raise ScenarioValidationError("data_class debe ser SIMULATED.")

    seed = config.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2147483647:
        raise ScenarioValidationError("seed debe ser entero entre 0 y 2147483647.")

    description = config.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ScenarioValidationError("description: campo obligatorio.")

    simulation = config.get("simulation", {})
    max_time = _positive_int(simulation.get("max_time_minutes"), "simulation.max_time_minutes", 10080)

    raw_vehicles = config.get("vehicles")
    raw_facilities = config.get("facilities")
    raw_stops = config.get("stops")
    raw_routes = config.get("routes")
    raw_travel = config.get("travel_times")

    for value, path in (
        (raw_vehicles, "vehicles"),
        (raw_facilities, "facilities"),
        (raw_stops, "stops"),
        (raw_routes, "routes"),
        (raw_travel, "travel_times"),
    ):
        if not isinstance(value, list) or not value:
            raise ScenarioValidationError(f"{path}: debe contener al menos un registro.")

    vehicles = {}
    for index, item in enumerate(raw_vehicles):
        path = f"vehicles[{index}]"
        vehicle_id = _text(item.get("vehicle_id"), f"{path}.vehicle_id")
        if vehicle_id in vehicles:
            raise ScenarioValidationError(f"{path}: vehicle_id duplicado.")
        _evidence(item.get("evidence"), f"{path}.evidence")
        vehicles[vehicle_id] = {
            "vehicle_id": vehicle_id,
            "capacity_t": _decimal(item.get("capacity_t"), f"{path}.capacity_t", Decimal("0.000001")),
            "start_location_id": _text(item.get("start_location_id"), f"{path}.start_location_id"),
            "disposal_facility_id": _text(item.get("disposal_facility_id"), f"{path}.disposal_facility_id"),
            "shift_minutes": _positive_int(item.get("shift_minutes"), f"{path}.shift_minutes", 10080),
        }

    facilities = {}
    for index, item in enumerate(raw_facilities):
        path = f"facilities[{index}]"
        facility_id = _text(item.get("facility_id"), f"{path}.facility_id")
        if facility_id in facilities:
            raise ScenarioValidationError(f"{path}: facility_id duplicado.")
        _evidence(item.get("evidence"), f"{path}.evidence")
        facilities[facility_id] = {
            "facility_id": facility_id,
            "location_id": _text(item.get("location_id"), f"{path}.location_id"),
            "unload_minutes": _decimal(item.get("unload_minutes"), f"{path}.unload_minutes"),
            "unloading_bays": _positive_int(item.get("unloading_bays"), f"{path}.unloading_bays", 100),
        }

    stops = {}
    for index, item in enumerate(raw_stops):
        path = f"stops[{index}]"
        stop_id = _text(item.get("stop_id"), f"{path}.stop_id")
        if stop_id in stops:
            raise ScenarioValidationError(f"{path}: stop_id duplicado.")
        legacy_evidence = item.get("evidence")
        _evidence(
            item.get("demand_evidence", legacy_evidence),
            f"{path}.demand_evidence",
        )
        _evidence(
            item.get("service_evidence", legacy_evidence),
            f"{path}.service_evidence",
        )
        stops[stop_id] = {
            "stop_id": stop_id,
            "location_id": _text(item.get("location_id"), f"{path}.location_id"),
            "demand_t": _decimal(item.get("demand_t"), f"{path}.demand_t"),
            "service_minutes": _decimal(item.get("service_minutes"), f"{path}.service_minutes"),
        }

    routes = {}
    assigned_stops = []
    for index, item in enumerate(raw_routes):
        path = f"routes[{index}]"
        vehicle_id = _text(item.get("vehicle_id"), f"{path}.vehicle_id")
        if vehicle_id not in vehicles:
            raise ScenarioValidationError(f"{path}: vehiculo inexistente {vehicle_id}.")
        if vehicle_id in routes:
            raise ScenarioValidationError(f"{path}: ruta duplicada para {vehicle_id}.")
        stop_ids = item.get("stop_ids")
        if not isinstance(stop_ids, list) or not stop_ids:
            raise ScenarioValidationError(f"{path}.stop_ids: ruta vacia.")
        normalized = [_text(value, f"{path}.stop_ids") for value in stop_ids]
        for stop_id in normalized:
            if stop_id not in stops:
                raise ScenarioValidationError(f"{path}: parada inexistente {stop_id}.")
        routes[vehicle_id] = normalized
        assigned_stops.extend(normalized)

    if set(routes) != set(vehicles):
        raise ScenarioValidationError("Debe existir exactamente una ruta para cada vehiculo.")
    if len(assigned_stops) != len(set(assigned_stops)):
        raise ScenarioValidationError("Una parada esta asignada a mas de una ruta.")
    if set(assigned_stops) != set(stops):
        raise ScenarioValidationError("Todas las paradas deben estar asignadas exactamente una vez.")

    for vehicle_id, route in routes.items():
        vehicle = vehicles[vehicle_id]
        if vehicle["disposal_facility_id"] not in facilities:
            raise ScenarioValidationError(
                f"{vehicle_id}: instalacion de descarga inexistente."
            )
        for stop_id in route:
            if stops[stop_id]["demand_t"] > vehicle["capacity_t"]:
                raise ScenarioValidationError(
                    f"{stop_id}: demanda supera la capacidad del vehiculo {vehicle_id}."
                )

    travel = {}
    known_locations = set()
    for vehicle in vehicles.values():
        known_locations.add(vehicle["start_location_id"])
    for facility in facilities.values():
        known_locations.add(facility["location_id"])
    for stop in stops.values():
        known_locations.add(stop["location_id"])

    for index, item in enumerate(raw_travel):
        path = f"travel_times[{index}]"
        origin = _text(item.get("from_location_id"), f"{path}.from_location_id")
        destination = _text(item.get("to_location_id"), f"{path}.to_location_id")
        if origin not in known_locations or destination not in known_locations:
            raise ScenarioValidationError(f"{path}: ubicacion desconocida.")
        if origin == destination:
            raise ScenarioValidationError(f"{path}: origen y destino son iguales.")
        key = (origin, destination)
        if key in travel:
            raise ScenarioValidationError(f"{path}: tramo duplicado {origin}->{destination}.")
        _evidence(item.get("evidence"), f"{path}.evidence")
        travel[key] = {
            "travel_minutes": _decimal(item.get("travel_minutes"), f"{path}.travel_minutes"),
            "distance_km": _decimal(item.get("distance_km", 0), f"{path}.distance_km"),
        }

    def require_leg(origin: str, destination: str, context: str) -> None:
        if origin != destination and (origin, destination) not in travel:
            raise ScenarioValidationError(
                f"Falta tramo {origin}->{destination}, requerido por {context}."
            )

    for vehicle_id, route in routes.items():
        vehicle = vehicles[vehicle_id]
        facility = facilities[vehicle["disposal_facility_id"]]
        depot = vehicle["start_location_id"]
        facility_location = facility["location_id"]
        route_locations = [stops[stop_id]["location_id"] for stop_id in route]

        previous = depot
        for location in route_locations:
            require_leg(previous, location, f"ruta {vehicle_id}")
            previous = location
        require_leg(previous, depot, f"retorno de {vehicle_id}")

        possible_origins = [depot] + route_locations
        for origin in possible_origins:
            require_leg(origin, facility_location, f"descarga de {vehicle_id}")
        require_leg(facility_location, depot, f"retorno desde descarga de {vehicle_id}")
        for location in route_locations:
            require_leg(facility_location, location, f"continuacion de ruta {vehicle_id}")

    return {
        "scenario_id": scenario_id,
        "seed": seed,
        "max_time_minutes": max_time,
        "vehicles": vehicles,
        "facilities": facilities,
        "stops": stops,
        "routes": routes,
        "travel": travel,
    }