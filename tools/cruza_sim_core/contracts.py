from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import re
from typing import Any

GENERATOR_VERSION = "cruza-sim-core/1.0.0"
TOLERANCE = Decimal("0.000001")
SCENARIO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")


class ScenarioValidationError(ValueError):
    pass


def _decimal(value: Any, field: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ScenarioValidationError(f"{field}: debe ser un numero decimal valido.")
    if not result.is_finite():
        raise ScenarioValidationError(f"{field}: no admite NaN ni infinito.")
    return result


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ScenarioValidationError(f"{field}: campo obligatorio.")
    return value.strip()


def _validate_evidence(evidence: Any, field: str, value: Decimal) -> None:
    if not isinstance(evidence, dict):
        raise ScenarioValidationError(f"{field}.evidence: se requiere procedencia explicita.")

    origin_type = _require_text(evidence.get("origin_type"), f"{field}.evidence.origin_type")
    if origin_type not in {"SOURCE", "HYPOTHESIS"}:
        raise ScenarioValidationError(
            f"{field}.evidence.origin_type: use SOURCE o HYPOTHESIS."
        )

    _require_text(evidence.get("justification"), f"{field}.evidence.justification")
    _require_text(evidence.get("owner"), f"{field}.evidence.owner")

    if evidence.get("approved") is not True:
        raise ScenarioValidationError(
            f"{field}.evidence.approved: el parametro debe estar aprobado explicitamente."
        )

    _require_text(evidence.get("approved_by"), f"{field}.evidence.approved_by")
    _require_text(evidence.get("approved_at"), f"{field}.evidence.approved_at")

    if origin_type == "SOURCE":
        _require_text(evidence.get("origin_ref"), f"{field}.evidence.origin_ref")
    else:
        _require_text(evidence.get("approval_ref"), f"{field}.evidence.approval_ref")

    sensitivity = evidence.get("sensitivity")
    if not isinstance(sensitivity, dict):
        raise ScenarioValidationError(
            f"{field}.evidence.sensitivity: se requiere rango min/max."
        )

    minimum = _decimal(sensitivity.get("min"), f"{field}.evidence.sensitivity.min")
    maximum = _decimal(sensitivity.get("max"), f"{field}.evidence.sensitivity.max")
    if minimum > maximum:
        raise ScenarioValidationError(f"{field}: el minimo de sensibilidad supera el maximo.")
    if value < minimum or value > maximum:
        raise ScenarioValidationError(
            f"{field}: el valor queda fuera del rango de sensibilidad aprobado."
        )


def _validate_weight_rows(rows: Any, expected_count: int, field: str, key_name: str):
    if not isinstance(rows, list) or len(rows) != expected_count:
        raise ScenarioValidationError(
            f"{field}: se requieren exactamente {expected_count} registros explicitos."
        )

    seen = set()
    parsed = []
    total = Decimal("0")

    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ScenarioValidationError(f"{field}[{index}]: debe ser un objeto.")

        key = row.get(key_name)
        if key_name == "day_index":
            if isinstance(key, bool) or not isinstance(key, int):
                raise ScenarioValidationError(f"{field}[{index}].day_index: debe ser entero.")
            if key < 0 or key >= expected_count:
                raise ScenarioValidationError(f"{field}[{index}].day_index: fuera del periodo.")
            normalized_key = key
        else:
            normalized_key = _require_text(key, f"{field}[{index}].{key_name}")

        if normalized_key in seen:
            raise ScenarioValidationError(f"{field}: clave duplicada {normalized_key}.")
        seen.add(normalized_key)

        weight = _decimal(row.get("weight"), f"{field}[{index}].weight")
        if weight < 0 or weight > 1:
            raise ScenarioValidationError(f"{field}[{index}].weight: debe estar entre 0 y 1.")
        _validate_evidence(row.get("evidence"), f"{field}[{index}].weight", weight)
        total += weight
        parsed.append((normalized_key, weight, row))

    if abs(total - Decimal("1")) > TOLERANCE:
        raise ScenarioValidationError(
            f"{field}: los pesos deben sumar 1. Recibido: {total}."
        )

    if key_name == "day_index":
        parsed.sort(key=lambda item: item[0])

    return parsed


def validate_scenario(config: Any) -> dict:
    if not isinstance(config, dict):
        raise ScenarioValidationError("La configuracion debe ser un objeto JSON.")

    scenario_id = _require_text(config.get("scenario_id"), "scenario_id")
    if not SCENARIO_ID_RE.fullmatch(scenario_id):
        raise ScenarioValidationError(
            "scenario_id: use 2-64 caracteres alfanumericos, punto, guion o guion bajo."
        )

    if config.get("data_class") != "SIMULATED":
        raise ScenarioValidationError("data_class debe ser exactamente SIMULATED.")

    seed = config.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0 or seed > 2147483647:
        raise ScenarioValidationError("seed debe ser un entero entre 0 y 2147483647.")

    period = config.get("period")
    if not isinstance(period, dict):
        raise ScenarioValidationError("period: se requiere start_date y days.")
    try:
        start_date = date.fromisoformat(_require_text(period.get("start_date"), "period.start_date"))
    except ValueError:
        raise ScenarioValidationError("period.start_date: use formato YYYY-MM-DD.")

    days = period.get("days")
    if isinstance(days, bool) or not isinstance(days, int) or days < 1 or days > 3650:
        raise ScenarioValidationError("period.days debe estar entre 1 y 3650.")

    demand = config.get("demand")
    if not isinstance(demand, dict):
        raise ScenarioValidationError("demand: se requiere total_quantity y unit.")

    total_quantity_obj = demand.get("total_quantity")
    if not isinstance(total_quantity_obj, dict):
        raise ScenarioValidationError("demand.total_quantity debe incluir value, unit y evidence.")

    total_quantity = _decimal(total_quantity_obj.get("value"), "demand.total_quantity.value")
    if total_quantity <= 0:
        raise ScenarioValidationError("demand.total_quantity.value debe ser mayor que cero.")

    unit = _require_text(total_quantity_obj.get("unit"), "demand.total_quantity.unit")
    _validate_evidence(
        total_quantity_obj.get("evidence"),
        "demand.total_quantity",
        total_quantity,
    )

    spatial = _validate_weight_rows(
        demand.get("spatial_weights"),
        len(demand.get("spatial_weights", [])) if isinstance(demand.get("spatial_weights"), list) else 0,
        "demand.spatial_weights",
        "unit_id",
    )
    if not spatial:
        raise ScenarioValidationError("demand.spatial_weights: no puede estar vacio.")

    temporal = _validate_weight_rows(
        demand.get("temporal_weights"),
        days,
        "demand.temporal_weights",
        "day_index",
    )

    expected_days = set(range(days))
    actual_days = {item[0] for item in temporal}
    if actual_days != expected_days:
        raise ScenarioValidationError("temporal_weights debe cubrir cada day_index una sola vez.")

    _require_text(config.get("description"), "description")
    _require_text(config.get("geography"), "geography")

    return {
        "scenario_id": scenario_id,
        "seed": seed,
        "start_date": start_date,
        "days": days,
        "total_quantity": total_quantity,
        "unit": unit,
        "spatial": spatial,
        "temporal": temporal,
    }