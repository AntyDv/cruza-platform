from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any


class ForecastOpsError(ValueError):
    pass


FORECAST_COLUMNS = {
    "series_id", "step", "forecast", "lower_p90", "upper_p90",
    "model_id", "model_method", "data_class", "source_data_class",
}


def _read_json(path: str | Path) -> dict:
    path = Path(path)
    if not path.is_file():
        raise ForecastOpsError(f"No existe el archivo: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ForecastOpsError(f"JSON no valido: {path}") from exc
    if not isinstance(value, dict):
        raise ForecastOpsError(f"El JSON debe contener un objeto: {path}")
    return value


def _sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _number(value: Any, field: str, line: int) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ForecastOpsError(f"Fila {line}: {field} no es numerico.") from exc
    if not math.isfinite(number) or number < 0:
        raise ForecastOpsError(f"Fila {line}: {field} debe ser finito y no negativo.")
    return number


def _load_forecast(path: str | Path, model: dict) -> tuple[dict[int, dict[str, dict]], str]:
    path = Path(path)
    if not path.is_file():
        raise ForecastOpsError(f"No existe forecast CSV: {path}")

    expected_model_id = str(model.get("model_id", "")).strip()
    if not expected_model_id:
        raise ForecastOpsError("model.json no contiene model_id.")
    if model.get("data_class") != "SIMULATED":
        raise ForecastOpsError("El modelo debe declarar data_class=SIMULATED.")
    if model.get("forecast_class") != "FORECAST_SIMULATED":
        raise ForecastOpsError("El modelo debe declarar forecast_class=FORECAST_SIMULATED.")
    selected_model = model.get("selected_model")
    if selected_model not in {"naive_last", "linear_trend"}:
        raise ForecastOpsError("selected_model no reconocido.")

    grouped: dict[int, dict[str, dict]] = {}
    seen = set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = sorted(FORECAST_COLUMNS - set(reader.fieldnames or []))
        if missing:
            raise ForecastOpsError("Forecast CSV incompleto: " + ", ".join(missing))

        for line, row in enumerate(reader, start=2):
            series_id = str(row.get("series_id", "")).strip()
            if not series_id:
                raise ForecastOpsError(f"Fila {line}: series_id vacio.")
            try:
                step = int(row["step"])
            except (TypeError, ValueError) as exc:
                raise ForecastOpsError(f"Fila {line}: step debe ser entero.") from exc
            if step < 0:
                raise ForecastOpsError(f"Fila {line}: step negativo.")
            if row["model_id"] != expected_model_id:
                raise ForecastOpsError(f"Fila {line}: model_id no coincide con model.json.")
            if row["model_method"] != selected_model:
                raise ForecastOpsError(f"Fila {line}: model_method no coincide con el modelo.")
            if row["data_class"] != "FORECAST_SIMULATED":
                raise ForecastOpsError(f"Fila {line}: solo se admite FORECAST_SIMULATED.")
            if row["source_data_class"] != "SIMULATED":
                raise ForecastOpsError(f"Fila {line}: source_data_class debe ser SIMULATED.")

            forecast = _number(row["forecast"], "forecast", line)
            lower = _number(row["lower_p90"], "lower_p90", line)
            upper = _number(row["upper_p90"], "upper_p90", line)
            if lower > forecast or forecast > upper:
                raise ForecastOpsError(
                    f"Fila {line}: intervalo P90 no contiene el pronostico."
                )

            key = (step, series_id)
            if key in seen:
                raise ForecastOpsError(
                    f"Fila {line}: duplicado para step={step}, series_id={series_id}."
                )
            seen.add(key)
            grouped.setdefault(step, {})[series_id] = {
                "forecast": forecast,
                "lower_p90": lower,
                "upper_p90": upper,
            }

    if not grouped:
        raise ForecastOpsError("El archivo de pronostico esta vacio.")

    expected_series = set(next(iter(grouped.values())))
    for step, values in grouped.items():
        if set(values) != expected_series:
            raise ForecastOpsError(
                f"step={step}: el conjunto de series espaciales no coincide."
            )

    model_series = set((model.get("coefficients") or {}).keys())
    if not expected_series.issubset(model_series):
        raise ForecastOpsError("El pronostico contiene series sin coeficientes en model.json.")

    return grouped, expected_model_id


def _validate_integration_manifest(path: str | Path) -> dict:
    manifest = _read_json(path)
    if manifest.get("data_class") != "SIMULATED":
        raise ForecastOpsError("integration_manifest debe declarar SIMULATED.")
    for key in ("g1", "g2"):
        item = manifest.get(key)
        if not isinstance(item, dict):
            raise ForecastOpsError(f"integration_manifest no contiene {key}.")
        if item.get("data_class") != "SIMULATED":
            raise ForecastOpsError(f"{key} no declara SIMULATED.")
        if str(item.get("unit", "")).strip().lower() not in {
            "t", "ton", "tonelada", "toneladas"
        }:
            raise ForecastOpsError(f"{key} no esta expresado en toneladas.")
    return manifest


def _load_mapping(
    series_ids: set[str],
    stop_ids: set[str],
    mapping_path: str | Path | None,
) -> dict[str, str]:
    if mapping_path:
        mapping = _read_json(mapping_path)
        mapping = {str(k).strip(): str(v).strip() for k, v in mapping.items()}
    else:
        mapping = {series_id: series_id for series_id in series_ids}

    if set(mapping) != series_ids:
        missing = sorted(series_ids - set(mapping))
        extra = sorted(set(mapping) - series_ids)
        raise ForecastOpsError(
            f"El mapa espacial no coincide. Faltan={missing}; sobran={extra}."
        )
    if len(set(mapping.values())) != len(mapping):
        raise ForecastOpsError("El mapa espacial asigna varias series a una misma parada.")
    if set(mapping.values()) != stop_ids:
        missing = sorted(stop_ids - set(mapping.values()))
        extra = sorted(set(mapping.values()) - stop_ids)
        raise ForecastOpsError(
            f"El mapa debe cubrir exactamente las paradas. Faltan={missing}; sobran={extra}."
        )
    return mapping


def _approval_evidence(
    approval: dict | None,
    forecast_path: Path,
    model_id: str,
    step: int,
    series_id: str,
) -> dict:
    if approval and approval.get("approved") is True:
        required = ("approval_ref", "justification", "owner", "approved_by", "approved_at")
        missing = [field for field in required if not str(approval.get(field, "")).strip()]
        if missing:
            raise ForecastOpsError(
                "La aprobacion esta marcada como aprobada, pero faltan: "
                + ", ".join(missing)
            )
        approved = True
        approval_ref = str(approval["approval_ref"]).strip()
        justification = str(approval["justification"]).strip()
        owner = str(approval["owner"]).strip()
        approved_by = str(approval["approved_by"]).strip()
        approved_at = str(approval["approved_at"]).strip()
    else:
        approved = False
        approval_ref = "PENDING_APPROVAL"
        justification = (
            "Demanda derivada de FORECAST_SIMULATED; pendiente de aprobacion "
            "antes de ejecutar SIM OPS."
        )
        owner = "PENDING_APPROVAL"
        approved_by = "PENDING_APPROVAL"
        approved_at = "PENDING_APPROVAL"

    source_ref = (
        f"{approval_ref}|{forecast_path.name}#model_id={model_id};"
        f"step={step};series_id={series_id}"
    )
    return {
        "origin_type": "SOURCE",
        "origin_ref": source_ref,
        "justification": justification,
        "owner": owner,
        "approved": approved,
        "approved_by": approved_by,
        "approved_at": approved_at,
    }


def _step_scenario_id(base_id: str, step: int) -> str:
    suffix = f"-F{step:03d}"
    return f"{base_id[:64 - len(suffix)]}{suffix}"


def _ops_cli(
    repo_root: Path,
    python_executable: str,
    command: str,
    config_path: Path,
    output_root: Path | None = None,
) -> subprocess.CompletedProcess:
    cli = repo_root / "tools" / "cruza_sim_ops" / "cli.py"
    if not cli.is_file():
        raise ForecastOpsError(f"No existe CLI SIM OPS: {cli}")
    args = [python_executable, str(cli), command, "--config", str(config_path)]
    if command == "run":
        if output_root is None:
            raise ForecastOpsError("run requiere output_root.")
        args.extend(["--output-root", str(output_root)])
    result = subprocess.run(
        args, cwd=str(repo_root), text=True, capture_output=True, check=False
    )
    if result.returncode != 0:
        raise ForecastOpsError(
            f"SIM OPS {command} fallo para {config_path.name}:\n"
            f"{result.stdout}\n{result.stderr}"
        )
    return result


def prepare_ops_package(
    forecast_csv: str | Path,
    model_json: str | Path,
    integration_manifest: str | Path,
    base_ops_config: str | Path,
    output_dir: str | Path,
    series_map: str | Path | None = None,
    approval_json: str | Path | None = None,
    python_executable: str = sys.executable,
) -> dict:
    forecast_path = Path(forecast_csv).resolve()
    model_path = Path(model_json).resolve()
    integration_path = Path(integration_manifest).resolve()
    base_path = Path(base_ops_config).resolve()
    out = Path(output_dir).resolve()

    if out.exists() and any(out.iterdir()):
        raise ForecastOpsError(
            f"El directorio de salida no esta vacio; usa otra ruta: {out}"
        )

    model = _read_json(model_path)
    grouped, model_id = _load_forecast(forecast_path, model)
    integration = _validate_integration_manifest(integration_path)
    base = _read_json(base_path)
    if base.get("data_class") != "SIMULATED":
        raise ForecastOpsError("El escenario base SIM OPS debe ser SIMULATED.")
    stops = base.get("stops")
    if not isinstance(stops, list) or not stops:
        raise ForecastOpsError("El escenario base no contiene stops.")
    stop_ids = {str(stop.get("stop_id", "")).strip() for stop in stops}
    if "" in stop_ids or len(stop_ids) != len(stops):
        raise ForecastOpsError("El escenario base contiene stop_id vacios o duplicados.")

    series_ids = set(next(iter(grouped.values())))
    mapping = _load_mapping(series_ids, stop_ids, series_map)
    reverse_mapping = {stop_id: series_id for series_id, stop_id in mapping.items()}

    approval = _read_json(approval_json) if approval_json else None
    approved = bool(approval and approval.get("approved") is True)

    repo_root = Path(__file__).resolve().parents[2]
    out.mkdir(parents=True, exist_ok=True)
    step_records = []

    for step, forecast_values in sorted(grouped.items()):
        config = deepcopy(base)
        config["scenario_id"] = _step_scenario_id(str(base["scenario_id"]), step)
        config["description"] = (
            str(base.get("description", "")).strip()
            + f" | Demanda por parada derivada de FORECAST_SIMULATED, step={step}."
        ).strip(" |")
        config["forecast_provenance"] = {
            "model_id": model_id,
            "model_method": model["selected_model"],
            "step": step,
            "forecast_csv_sha256": _sha256(forecast_path),
            "integration_manifest_sha256": _sha256(integration_path),
            "source_data_class": "SIMULATED",
            "forecast_data_class": "FORECAST_SIMULATED",
            "unit": "t",
        }

        for stop in config["stops"]:
            stop_id = str(stop["stop_id"])
            series_id = reverse_mapping[stop_id]
            value = forecast_values[series_id]["forecast"]
            stop["demand_t"] = value

            if "service_evidence" not in stop:
                if "evidence" not in stop:
                    raise ForecastOpsError(
                        f"{stop_id}: falta evidencia original para service_minutes."
                    )
                stop["service_evidence"] = deepcopy(stop["evidence"])

            stop["demand_evidence"] = _approval_evidence(
                approval, forecast_path, model_id, step, series_id
            )

        step_dir = out / f"step_{step:03d}"
        step_dir.mkdir(parents=True, exist_ok=True)
        config_path = step_dir / "scenario_ops.json"
        config_path.write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        if approved:
            _ops_cli(repo_root, python_executable, "validate", config_path)

        step_records.append({
            "step": step,
            "scenario_id": config["scenario_id"],
            "config": str(config_path.resolve()),
            "status": "READY_FOR_EXECUTION" if approved else "PENDING_APPROVAL",
            "series_count": len(forecast_values),
        })

    if not approval:
        (out / "approval.template.json").write_text(
            json.dumps({
                "approval_ref": "COMPLETAR_REFERENCIA_DE_APROBACION",
                "justification": "Justificar la autorizacion del uso de demanda pronosticada en SIM OPS.",
                "owner": "RESPONSABLE",
                "approved": False,
                "approved_by": "",
                "approved_at": "",
            }, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    manifest = {
        "package_version": "1.0.0",
        "status": "READY_FOR_EXECUTION" if approved else "PENDING_APPROVAL",
        "data_class": "SIMULATED",
        "forecast_class": "FORECAST_SIMULATED",
        "model_id": model_id,
        "model_method": model["selected_model"],
        "unit": "t",
        "source_hashes": {
            "forecast_csv": _sha256(forecast_path),
            "model_json": _sha256(model_path),
            "integration_manifest": _sha256(integration_path),
            "base_ops_config": _sha256(base_path),
        },
        "series_to_stop_mapping": mapping,
        "approval_ref": (
            str(approval.get("approval_ref", "")) if approved else None
        ),
        "steps": step_records,
    }
    (out / "forecast_ops_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def run_ops_package(
    package_dir: str | Path,
    output_root: str | Path,
    python_executable: str = sys.executable,
) -> dict:
    package = Path(package_dir).resolve()
    manifest_path = package / "forecast_ops_manifest.json"
    manifest = _read_json(manifest_path)
    if manifest.get("status") != "READY_FOR_EXECUTION":
        raise ForecastOpsError(
            "El paquete esta PENDING_APPROVAL. Aprueba la demanda y vuelve a ejecutar prepare-ops."
        )

    repo_root = Path(__file__).resolve().parents[2]
    output = Path(output_root).resolve()
    output.mkdir(parents=True, exist_ok=True)
    results = []

    for item in manifest.get("steps", []):
        config_path = Path(item["config"])
        if not config_path.is_file():
            raise ForecastOpsError(f"No existe configuracion del step {item.get('step')}.")
        result = _ops_cli(
            repo_root, python_executable, "run", config_path,
            output_root=output,
        )
        start = result.stdout.find("{")
        if start < 0:
            raise ForecastOpsError("SIM OPS no devolvio el resumen JSON esperado.")
        try:
            payload = json.loads(result.stdout[start:])
        except json.JSONDecodeError as exc:
            raise ForecastOpsError("Resumen JSON de SIM OPS no valido.") from exc

        run_dir = Path(payload["output_dir"])
        provenance = {
            "package_version": manifest["package_version"],
            "model_id": manifest["model_id"],
            "model_method": manifest["model_method"],
            "forecast_step": item["step"],
            "forecast_class": "FORECAST_SIMULATED",
            "source_data_class": "SIMULATED",
            "unit": "t",
            "forecast_ops_manifest_sha256": _sha256(manifest_path),
            "approval_ref": manifest.get("approval_ref"),
            "sim_ops_run_id": payload["run_id"],
            "sim_ops_scenario_id": payload["scenario_id"],
        }
        (run_dir / "forecast_provenance.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        results.append(payload)

    report = {
        "status": "PASS",
        "package_status": manifest["status"],
        "model_id": manifest["model_id"],
        "data_class": "SIMULATED",
        "forecast_class": "FORECAST_SIMULATED",
        "runs": results,
    }
    (package / "ops_batch_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report