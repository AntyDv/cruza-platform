from __future__ import annotations

import json
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

from app.core.access import Database, Staff

router = APIRouter(tags=["platform"])
ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DASHBOARD = ROOT / "apps" / "admin-web" / "index.html"
WORKSPACE = ROOT / "data" / "workspace" / "dashboard_runs"

MODULES = [
    ("CRUZA-DATA", "data/qa/minam/qa_report.json"),
    ("SIM CORE", "tools/cruza_sim_core"),
    ("SIM OPS", "tools/cruza_sim_ops"),
    ("FORECAST", "tools/cruza_forecast"),
    ("OPTIMIZER", "tools/cruza_optimizer"),
    ("EVAL", "tools/cruza_integration/eval_adapter.py"),
]


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        return value if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _module_status(name: str, relative: str) -> dict[str, Any]:
    target = ROOT / relative
    if name == "CRUZA-DATA":
        report = _read_json(target)
        if not report:
            return {
                "module": name,
                "status": "PENDING",
                "detail": "No hay reporte QA legible.",
            }
        return {
            "module": name,
            "status": str(report.get("status", "UNKNOWN")),
            "detail": "QA de fuentes MINAM.",
            "path": relative,
        }
    if not target.exists():
        return {
            "module": name,
            "status": "PENDING",
            "detail": "No se encontraron archivos.",
        }
    if target.is_file():
        return {
            "module": name,
            "status": "IMPLEMENTED",
            "detail": "Componente instalado.",
        }
    return {
        "module": name,
        "status": "IMPLEMENTED",
        "detail": "Componente instalado; requiere entradas para ejecutar.",
    }


def _new_run_dir(user: Staff, prefix: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    path = WORKSPACE / str(user.tenant_id) / f"{stamp}_{prefix}_{uuid.uuid4().hex[:8]}"
    path.mkdir(parents=True, exist_ok=False)
    return path


def _save_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def _require_object(payload: dict, key: str) -> dict:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise HTTPException(status_code=422, detail=f"'{key}' debe ser un objeto JSON.")
    if value.get("data_class") != "SIMULATED" or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,80}", str(value.get("scenario_id", ""))
    ):
        raise HTTPException(
            422, "Se requiere un escenario SIMULATED con identificador válido"
        )
    if len(json.dumps(value)) > 4000000:
        raise HTTPException(
            413, "Escenario demasiado grande para ejecución interactiva"
        )

    def check_classes(item):
        if isinstance(item, dict):
            if item.get("data_class", "SIMULATED") != "SIMULATED":
                raise HTTPException(
                    422, "Clases de datos incompatibles en el escenario"
                )
            for nested in item.values():
                check_classes(nested)
        elif isinstance(item, list):
            for child in item:
                check_classes(child)

    check_classes(value)
    solver = value.get("solver")
    if isinstance(solver, dict) and "time_limit_seconds" in solver:
        time_limit = solver["time_limit_seconds"]
        if type(time_limit) is not int or not 1 <= time_limit <= 60:
            raise HTTPException(
                422, "Usa entre 1 y 60 segundos en el panel interactivo"
            )
    return value


def safe_result(result):
    return json.loads(
        json.dumps(result, default=str)
        .replace(json.dumps(str(ROOT))[1:-1], ".")
        .replace(ROOT.as_posix(), ".")
    )


@router.get("/platform/health")
def platform_health():
    return {
        "service": "CRUZA API",
        "status": "ok",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/platform/summary")
def platform_summary(user: Staff):
    modules = [_module_status(name, relative) for name, relative in MODULES]
    return {
        "platform": "CRUZA",
        "api_status": "ok",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "modules": modules,
        "module_count": len(modules),
        "modules_with_outputs": sum(
            1
            for item in modules
            if item["status"] not in {"PENDING", "IMPLEMENTED", "UNKNOWN"}
        ),
        "data_policy": {
            "SIMULATED": "Escenarios de laboratorio; no equivalen a observaciones municipales.",
            "OBSERVED": "Registros observados de campo.",
            "DERIVED": "Resultados calculados a partir de fuentes identificadas.",
            "OFFICIAL_ESTIMATED": "Estadisticas o estimaciones oficiales.",
        },
        "validation_scope": "Las pruebas de laboratorio no acreditan precision predictiva municipal ni despliegue operativo.",
    }


@router.get("/platform/runs")
def platform_runs(user: Staff):
    roots = [WORKSPACE / str(user.tenant_id)]
    names = (
        "evaluation_report.json",
        "evaluation_manifest.json",
        "optimization_summary.json",
        "optimization_manifest.json",
        "run_manifest.json",
        "model_card.json",
    )
    found = []
    seen = set()
    for directory in roots:
        if not directory.exists():
            continue
        for name in names:
            for path in directory.rglob(name):
                if path in seen or not path.is_file():
                    continue
                seen.add(path)
                payload = _read_json(path) or {}
                found.append(
                    {
                        "artifact": str(path.relative_to(ROOT)).replace("\\", "/"),
                        "artifact_type": path.name,
                        "status": payload.get("status", "OUTPUT_FOUND"),
                        "run_id": payload.get("run_id"),
                        "scenario_id": payload.get("scenario_id"),
                        "data_class": payload.get("data_class")
                        or payload.get("result_class"),
                        "modified_at": datetime.fromtimestamp(
                            path.stat().st_mtime, timezone.utc
                        ).isoformat(),
                    }
                )
    found.sort(key=lambda item: item["modified_at"], reverse=True)
    return {"count": len(found), "items": found[:100]}


@router.post("/platform/execute/evaluation")
async def execute_evaluation(user: Staff, db: Database, payload: dict = Body(...)):
    optimizer_config = _require_object(payload, "optimizer_config")
    ops_config = _require_object(payload, "ops_config")
    run_dir = _new_run_dir(user, "evaluation")
    optimizer_path = run_dir / "inputs" / "optimizer_config.json"
    ops_path = run_dir / "inputs" / "sim_ops_config.json"
    _save_json(optimizer_path, optimizer_config)
    _save_json(ops_path, ops_config)
    try:
        from tools.cruza_integration.eval_adapter import run_evaluation

        result = await run_in_threadpool(
            run_evaluation,
            optimizer_path,
            ops_path,
            run_dir / "result",
            sys.executable,
        )
        await db.commit()
        return {
            "status": "COMPLETED",
            "data_class": "SIMULATED",
            "run_dir": str(run_dir.relative_to(ROOT)).replace("\\", "/"),
            "result": safe_result(result),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="Revisa el contrato, la matriz y las evidencias del escenario",
        ) from exc


@router.post("/platform/execute/optimizer")
async def execute_optimizer(user: Staff, db: Database, payload: dict = Body(...)):
    config = _require_object(payload, "config")
    run_dir = _new_run_dir(user, "optimizer")
    config_path = run_dir / "inputs" / "optimizer_config.json"
    _save_json(config_path, config)
    try:
        from tools.cruza_optimizer.engine import optimize_scenario

        result = await run_in_threadpool(
            optimize_scenario, config_path, run_dir / "result"
        )
        await db.commit()
        return {
            "status": "COMPLETED",
            "data_class": result.get("data_class", config.get("data_class")),
            "run_dir": str(run_dir.relative_to(ROOT)).replace("\\", "/"),
            "result": safe_result(result),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="Revisa el contrato, la matriz y las evidencias del escenario",
        ) from exc


@router.post("/platform/execute/sim-ops")
async def execute_sim_ops(user: Staff, db: Database, payload: dict = Body(...)):
    config = _require_object(payload, "config")
    run_dir = _new_run_dir(user, "sim_ops")
    config_path = run_dir / "inputs" / "sim_ops_config.json"
    _save_json(config_path, config)
    try:
        from tools.cruza_sim_ops.engine import run_simulation

        result = await run_in_threadpool(
            run_simulation, config_path, run_dir / "result"
        )
        await db.commit()
        return {
            "status": "COMPLETED",
            "data_class": "SIMULATED",
            "run_dir": str(run_dir.relative_to(ROOT)).replace("\\", "/"),
            "result": safe_result(result),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="Revisa el contrato, la matriz y las evidencias del escenario",
        ) from exc


@router.post("/platform/execute/sim-core")
async def execute_sim_core(user: Staff, db: Database, payload: dict = Body(...)):
    config = _require_object(payload, "config")
    period = config.get("period")
    demand = config.get("demand")
    if (
        not isinstance(period, dict)
        or not isinstance(demand, dict)
        or type(period.get("days")) is not int
        or not isinstance(demand.get("spatial_weights"), list)
    ):
        raise HTTPException(422, "Faltan periodo o pesos espaciales")
    if period["days"] * len(demand["spatial_weights"]) > 100000:
        raise HTTPException(413, "Usa el modo por lotes para más de 100 000 registros")
    run_dir = _new_run_dir(user, "sim_core")
    config_path = run_dir / "inputs" / "sim_core_config.json"
    _save_json(config_path, config)
    try:
        from tools.cruza_sim_core.generator import run_scenario

        result = await run_in_threadpool(run_scenario, config_path, run_dir / "result")
        await db.commit()
        return {
            "status": "COMPLETED",
            "data_class": "SIMULATED",
            "run_dir": str(run_dir.relative_to(ROOT)).replace("\\", "/"),
            "result": safe_result(result),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="Revisa el contrato, la matriz y las evidencias del escenario",
        ) from exc


@router.get("/platform/artifact")
def get_artifact(user: Staff, path: str = Query(..., min_length=1)):
    candidate = (ROOT / path).resolve()
    allowed = [(WORKSPACE / str(user.tenant_id)).resolve()]
    if not any(candidate == base or base in candidate.parents for base in allowed):
        raise HTTPException(
            status_code=403,
            detail="Ruta fuera de los directorios de resultados permitidos.",
        )
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="No se encontro el artefacto.")
    if candidate.suffix == ".json":
        artifact = _read_json(candidate)
        if artifact is not None:
            return JSONResponse(safe_result(artifact))
    if candidate.suffix != ".csv":
        raise HTTPException(404, "Formato no disponible")
    return FileResponse(candidate, filename=candidate.name)


@router.get("/dashboard", include_in_schema=False)
def dashboard():
    return FileResponse(DASHBOARD, media_type="text/html")


@router.get("/dashboard/admin.js", include_in_schema=False)
def admin_script():
    return FileResponse(DASHBOARD.with_name("admin.js"), media_type="text/javascript")
