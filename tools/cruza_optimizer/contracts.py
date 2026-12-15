from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from typing import Any

OPTIMIZER_VERSION = "cruza-optimizer/1.0.0"
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
ALLOWED_DATA_CLASSES = {"SIMULATED", "OBSERVED", "DERIVED", "OFFICIAL_ESTIMATED"}


class ScenarioValidationError(ValueError):
    pass


def _text(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ScenarioValidationError(f"{path}: campo obligatorio.")
    result = value.strip()
    if not ID_RE.fullmatch(result):
        raise ScenarioValidationError(f"{path}: formato no valido.")
    return result


def _number(value: Any, path: str, minimum: Decimal = Decimal("0"), strict: bool = False) -> Decimal:
    if isinstance(value, bool):
        raise ScenarioValidationError(f"{path}: debe ser numerico.")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ScenarioValidationError(f"{path}: debe ser numerico.")
    if not result.is_finite():
        raise ScenarioValidationError(f"{path}: no admite NaN ni infinito.")
    if result < minimum or (strict and result == minimum):
        operator = "mayor que" if strict else "mayor o igual que"
        raise ScenarioValidationError(f"{path}: debe ser {operator} {minimum}.")
    return result


def _integer(value: Any, path: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ScenarioValidationError(f"{path}: debe ser entero entre {minimum} y {maximum}.")
    return value


def _evidence(value: Any, path: str, data_class: str) -> None:
    if not isinstance(value, dict):
        raise ScenarioValidationError(f"{path}: falta evidencia de procedencia.")
    origin_type = value.get("origin_type")
    if not isinstance(origin_type, str) or origin_type not in {"SOURCE", "HYPOTHESIS"}:
        raise ScenarioValidationError(f"{path}.origin_type: use SOURCE o HYPOTHESIS.")
    if data_class != "SIMULATED" and origin_type != "SOURCE":
        raise ScenarioValidationError(
            f"{path}.origin_type: {data_class} requiere evidencia SOURCE; HYPOTHESIS solo se admite en SIMULATED."
        )
    for field in ("justification", "owner", "approved_by", "approved_at"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            raise ScenarioValidationError(f"{path}.{field}: campo obligatorio.")
    if value.get("approved") is not True:
        raise ScenarioValidationError(f"{path}.approved: el parametro no esta aprobado.")
    ref_field = "origin_ref" if origin_type == "SOURCE" else "approval_ref"
    if not isinstance(value.get(ref_field), str) or not value[ref_field].strip():
        raise ScenarioValidationError(f"{path}.{ref_field}: referencia obligatoria.")


def validate_scenario(config: Any) -> dict:
    if not isinstance(config, dict):
        raise ScenarioValidationError("La configuracion debe ser un objeto JSON.")

    scenario_id = _text(config.get("scenario_id"), "scenario_id")
    data_class = config.get("data_class")
    if not isinstance(data_class, str) or data_class not in ALLOWED_DATA_CLASSES:
        raise ScenarioValidationError(
            "data_class debe ser SIMULATED, OBSERVED, DERIVED u OFFICIAL_ESTIMATED."
        )
    description = config.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ScenarioValidationError("description: campo obligatorio.")

    solver = config.get("solver", {})
    if not isinstance(solver, dict):
        raise ScenarioValidationError("solver debe ser un objeto.")
    time_limit_seconds = _integer(
        solver.get("time_limit_seconds", 5), "solver.time_limit_seconds", 1, 300
    )

    raw_vehicles = config.get("vehicles")
    raw_stops = config.get("stops")
    raw_travel = config.get("travel_times")
    for value, path in ((raw_vehicles, "vehicles"), (raw_stops, "stops"), (raw_travel, "travel_times")):
        if not isinstance(value, list) or not value:
            raise ScenarioValidationError(f"{path}: debe contener al menos un registro.")

    vehicles: dict[str, dict] = {}
    for index, item in enumerate(raw_vehicles):
        path = f"vehicles[{index}]"
        if not isinstance(item, dict):
            raise ScenarioValidationError(f"{path}: debe ser un objeto.")
        vehicle_id = _text(item.get("vehicle_id"), f"{path}.vehicle_id")
        if vehicle_id in vehicles:
            raise ScenarioValidationError(f"{path}: vehicle_id duplicado.")
        start = _text(item.get("start_location_id"), f"{path}.start_location_id")
        end = _text(item.get("end_location_id"), f"{path}.end_location_id")
        capacity = _number(item.get("capacity_t"), f"{path}.capacity_t", strict=True)
        shift_start = _integer(item.get("shift_start_minute"), f"{path}.shift_start_minute", 0, 10080)
        shift_end = _integer(item.get("shift_end_minute"), f"{path}.shift_end_minute", 1, 10080)
        if shift_end <= shift_start:
            raise ScenarioValidationError(f"{path}: shift_end_minute debe ser mayor que shift_start_minute.")
        _evidence(item.get("capacity_evidence"), f"{path}.capacity_evidence", data_class)
        _evidence(item.get("shift_evidence"), f"{path}.shift_evidence", data_class)
        _evidence(item.get("location_evidence"), f"{path}.location_evidence", data_class)
        vehicles[vehicle_id] = {
            "vehicle_id": vehicle_id,
            "start_location_id": start,
            "end_location_id": end,
            "capacity_t": capacity,
            "capacity_units": int((capacity * Decimal("1000000")).to_integral_value()),
            "shift_start_minute": shift_start,
            "shift_end_minute": shift_end,
        }

    stops: dict[str, dict] = {}
    for index, item in enumerate(raw_stops):
        path = f"stops[{index}]"
        if not isinstance(item, dict):
            raise ScenarioValidationError(f"{path}: debe ser un objeto.")
        stop_id = _text(item.get("stop_id"), f"{path}.stop_id")
        if stop_id in stops:
            raise ScenarioValidationError(f"{path}: stop_id duplicado.")
        location = _text(item.get("location_id"), f"{path}.location_id")
        demand = _number(item.get("demand_t"), f"{path}.demand_t")
        service = _number(item.get("service_minutes"), f"{path}.service_minutes")
        _evidence(item.get("demand_evidence"), f"{path}.demand_evidence", data_class)
        _evidence(item.get("service_evidence"), f"{path}.service_evidence", data_class)
        _evidence(item.get("location_evidence"), f"{path}.location_evidence", data_class)
        window = item.get("time_window")
        if window is not None:
            if not isinstance(window, dict):
                raise ScenarioValidationError(f"{path}.time_window: debe ser un objeto.")
            start = _integer(window.get("start_minute"), f"{path}.time_window.start_minute", 0, 10080)
            end = _integer(window.get("end_minute"), f"{path}.time_window.end_minute", 0, 10080)
            if end < start:
                raise ScenarioValidationError(f"{path}.time_window: fin anterior al inicio.")
            earliest_shift = min(v["shift_start_minute"] for v in vehicles.values())
            latest_shift = max(v["shift_end_minute"] for v in vehicles.values())
            if end < earliest_shift or start > latest_shift:
                raise ScenarioValidationError(f"{path}.time_window: fuera del horizonte de todos los turnos.")
            _evidence(item.get("time_window_evidence"), f"{path}.time_window_evidence", data_class)
            normalized_window = (start, end)
        else:
            normalized_window = None
        stops[stop_id] = {
            "stop_id": stop_id,
            "location_id": location,
            "demand_t": demand,
            "demand_units": int((demand * Decimal("1000000")).to_integral_value()),
            "service_minutes": service,
            "service_seconds": int((service * Decimal("60")).to_integral_value()),
            "time_window": normalized_window,
        }

    max_capacity = max(v["capacity_t"] for v in vehicles.values())
    for stop_id, stop in stops.items():
        if stop["demand_t"] > max_capacity:
            raise ScenarioValidationError(
                f"{stop_id}: demanda individual supera la capacidad de toda la flota."
            )

    locations = set()
    for vehicle in vehicles.values():
        locations.add(vehicle["start_location_id"])
        locations.add(vehicle["end_location_id"])
    for stop in stops.values():
        locations.add(stop["location_id"])

    travel: dict[tuple[str, str], dict] = {}
    for index, item in enumerate(raw_travel):
        path = f"travel_times[{index}]"
        if not isinstance(item, dict):
            raise ScenarioValidationError(f"{path}: debe ser un objeto.")
        origin = _text(item.get("from_location_id"), f"{path}.from_location_id")
        destination = _text(item.get("to_location_id"), f"{path}.to_location_id")
        if origin not in locations or destination not in locations:
            raise ScenarioValidationError(f"{path}: ubicacion no utilizada por el escenario.")
        if origin == destination:
            raise ScenarioValidationError(f"{path}: no se deben declarar diagonales.")
        key = (origin, destination)
        if key in travel:
            raise ScenarioValidationError(f"{path}: tramo dirigido duplicado {origin}->{destination}.")
        minutes = _number(item.get("travel_minutes"), f"{path}.travel_minutes", strict=True)
        distance = _number(item.get("distance_km"), f"{path}.distance_km")
        _evidence(item.get("evidence"), f"{path}.evidence", data_class)
        travel[key] = {
            "travel_minutes": minutes,
            "travel_seconds": int((minutes * Decimal("60")).to_integral_value()),
            "distance_km": distance,
            "distance_m": int((distance * Decimal("1000")).to_integral_value()),
        }

    missing = []
    ordered_locations = sorted(locations)
    for origin in ordered_locations:
        for destination in ordered_locations:
            if origin != destination and (origin, destination) not in travel:
                missing.append(f"{origin}->{destination}")
    if missing:
        sample = ", ".join(missing[:8])
        suffix = " ..." if len(missing) > 8 else ""
        raise ScenarioValidationError(f"Matriz vial dirigida incompleta: faltan {sample}{suffix}.")

    return {
        "scenario_id": scenario_id,
        "data_class": data_class,
        "description": description.strip(),
        "time_limit_seconds": time_limit_seconds,
        "vehicles": vehicles,
        "stops": stops,
        "travel": travel,
        "locations": ordered_locations,
    }