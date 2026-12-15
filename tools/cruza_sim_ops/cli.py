from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__:
    from .contracts import validate_scenario, ScenarioValidationError, GENERATOR_VERSION
else:
    from contracts import validate_scenario, ScenarioValidationError, GENERATOR_VERSION
if __package__:
    from .engine import run_simulation
else:
    from engine import run_simulation


def main() -> int:
    parser = argparse.ArgumentParser(
        description="CRUZA SIM OPS: simulacion operacional de recoleccion con SimPy."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="Validar escenario operacional.")
    validate_parser.add_argument("--config", required=True)

    run_parser = subparsers.add_parser("run", help="Ejecutar simulacion operacional.")
    run_parser.add_argument("--config", required=True)
    run_parser.add_argument("--output-root", default="data/simulated/operations")

    args = parser.parse_args()
    try:
        if args.command == "validate":
            config = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
            parsed = validate_scenario(config)
            print("CRUZA SIM OPS: CONFIGURACION VALIDA")
            print(f"Version: {GENERATOR_VERSION}")
            print(f"Escenario: {parsed['scenario_id']}")
            print(f"Vehiculos: {len(parsed['vehicles'])}")
            print(f"Paradas: {len(parsed['stops'])}")
            print(f"Instalaciones: {len(parsed['facilities'])}")
            print("Clase de datos: SIMULATED")
            return 0

        result = run_simulation(args.config, args.output_root)
        print("CRUZA SIM OPS: SIMULACION COMPLETADA")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    except (ScenarioValidationError, json.JSONDecodeError, OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())