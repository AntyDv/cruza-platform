from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import FileResponse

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
    ("FORECAST", "data/sim/forecast_demo"),
    ("OPTIMIZER", "tools/cruza_optimizer"),
    ("EVAL", "tools/cruza_integration/eval_adapter.py"),
]


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        return value if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _latest_json(directory: Path, names: tuple[str, ...]) -> Path | None:
    if not directory.exists():
        return None
    candidates = []
    for name in names:
        candidates.extend(directory.rglob(name))
    candidates = [p for p in candidates if p.is_file()]
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def _module_status(name: str, relative: str) -> dict[str, Any]:
    target = ROOT / relative
    if name == "CRUZA-DATA":
        report = _read_json(target)
        if not report:
            return {"module": name, "status": "PENDING", "detail": "No hay reporte QA legible."}
        return {
            "module": name,
            "status": str(report.get("status", "UNKNOWN")),
            "detail": "QA de fuentes MINAM.",
            "path": relative,
        }
    if not target.exists():
        return {"module": name, "status": "PENDING", "detail": "No se encontraron archivos."}
    if target.is_file():
        return {"module": name, "status": "IMPLEMENTED", "detail": "Componente instalado."}
    return {"module": name, "status": "IMPLEMENTED", "detail": "Componente instalado; requiere entradas para ejecutar."}


def _new_run_dir(prefix: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    path = WORKSPACE / f"{stamp}_{prefix}_{uuid.uuid4().hex[:8]}"
    path.mkdir(parents=True, exist_ok=False)
    return path


def _save_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _require_object(payload: dict, key: str) -> dict:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise HTTPException(status_code=422, detail=f"'{key}' debe ser un objeto JSON.")
    return value


@router.get("/platform/health")
def platform_health():
    return {
        "service": "CRUZA API",
        "status": "ok",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/platform/summary")
def platform_summary():
    modules = [_module_status(name, relative) for name, relative in MODULES]
    return {
        "platform": "CRUZA",
        "api_status": "ok",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "modules": modules,
        "module_count": len(modules),
        "modules_with_outputs": sum(1 for item in modules if item["status"] not in {"PENDING", "IMPLEMENTED", "UNKNOWN"}),
        "data_policy": {
            "SIMULATED": "Escenarios de laboratorio; no equivalen a observaciones municipales.",
            "OBSERVED": "Registros observados de campo.",
            "DERIVED": "Resultados calculados a partir de fuentes identificadas.",
            "OFFICIAL_ESTIMATED": "Estadisticas o estimaciones oficiales.",
        },
        "validation_scope": "Las pruebas de laboratorio no acreditan precision predictiva municipal ni despliegue operativo.",
    }


@router.get("/platform/runs")
def platform_runs():
    roots = [
        ROOT / "data" / "workspace" / "dashboard_runs",
        ROOT / "data" / "evaluation",
        ROOT / "data" / "optimization",
        ROOT / "data" / "simulated",
        ROOT / "data" / "sim",
    ]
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
                found.append({
                    "artifact": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "artifact_type": path.name,
                    "status": payload.get("status", "OUTPUT_FOUND"),
                    "run_id": payload.get("run_id"),
                    "scenario_id": payload.get("scenario_id"),
                    "data_class": payload.get("data_class") or payload.get("result_class"),
                    "modified_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
                })
    found.sort(key=lambda item: item["modified_at"], reverse=True)
    return {"count": len(found), "items": found[:100]}


@router.post("/platform/execute/evaluation")
def execute_evaluation(payload: dict = Body(...)):
    optimizer_config = _require_object(payload, "optimizer_config")
    ops_config = _require_object(payload, "ops_config")
    run_dir = _new_run_dir("evaluation")
    optimizer_path = run_dir / "inputs" / "optimizer_config.json"
    ops_path = run_dir / "inputs" / "sim_ops_config.json"
    _save_json(optimizer_path, optimizer_config)
    _save_json(ops_path, ops_config)
    try:
        from tools.cruza_integration.eval_adapter import run_evaluation
        result = run_evaluation(
            optimizer_path,
            ops_path,
            run_dir / "result",
            sys.executable,
        )
        return {
            "status": "COMPLETED",
            "data_class": "SIMULATED",
            "run_dir": str(run_dir.relative_to(ROOT)).replace("\\", "/"),
            "result": result,
        }
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"EVAL no pudo completar el escenario: {exc}") from exc


@router.post("/platform/execute/optimizer")
def execute_optimizer(payload: dict = Body(...)):
    config = _require_object(payload, "config")
    run_dir = _new_run_dir("optimizer")
    config_path = run_dir / "inputs" / "optimizer_config.json"
    _save_json(config_path, config)
    try:
        from tools.cruza_optimizer.engine import optimize_scenario
        result = optimize_scenario(config_path, run_dir / "result")
        return {
            "status": "COMPLETED",
            "data_class": result.get("data_class", config.get("data_class")),
            "run_dir": str(run_dir.relative_to(ROOT)).replace("\\", "/"),
            "result": result,
        }
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"OPTIMIZER no pudo completar el escenario: {exc}") from exc


@router.post("/platform/execute/sim-ops")
def execute_sim_ops(payload: dict = Body(...)):
    config = _require_object(payload, "config")
    run_dir = _new_run_dir("sim_ops")
    config_path = run_dir / "inputs" / "sim_ops_config.json"
    _save_json(config_path, config)
    try:
        from tools.cruza_sim_ops.engine import run_simulation
        result = run_simulation(config_path, run_dir / "result")
        return {
            "status": "COMPLETED",
            "data_class": "SIMULATED",
            "run_dir": str(run_dir.relative_to(ROOT)).replace("\\", "/"),
            "result": result,
        }
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"SIM OPS no pudo completar el escenario: {exc}") from exc


@router.get("/platform/artifact")
def get_artifact(path: str = Query(..., min_length=1)):
    candidate = (ROOT / path).resolve()
    allowed = [
        (ROOT / "data" / "workspace").resolve(),
        (ROOT / "data" / "evaluation").resolve(),
        (ROOT / "data" / "optimization").resolve(),
        (ROOT / "data" / "simulated").resolve(),
        (ROOT / "data" / "sim").resolve(),
    ]
    if not any(candidate == base or base in candidate.parents for base in allowed):
        raise HTTPException(status_code=403, detail="Ruta fuera de los directorios de resultados permitidos.")
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="No se encontro el artefacto.")
    return FileResponse(candidate, filename=candidate.name)


@router.get("/dashboard", include_in_schema=False)
def dashboard():
    return FileResponse(DASHBOARD, media_type="text/html")