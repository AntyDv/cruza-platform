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
    from .generator import run_scenario
else:
    from generator import run_scenario


def main() -> int:
    parser = argparse.ArgumentParser(
        description="CRUZA SIM CORE: escenarios virtuales con procedencia y aprobacion."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="Validar contrato de escenario.")
    validate_parser.add_argument("--config", required=True)

    run_parser = subparsers.add_parser("run", help="Generar demanda virtual aprobada.")
    run_parser.add_argument("--config", required=True)
    run_parser.add_argument(
        "--output-root",
        default="data/simulated",
        help="Directorio separado para resultados SIMULATED.",
    )

    args = parser.parse_args()

    try:
        if args.command == "validate":
            config = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
            parsed = validate_scenario(config)
            print("CRUZA SIM CORE: CONFIGURACION VALIDA")
            print(f"Version: {GENERATOR_VERSION}")
            print(f"Escenario: {parsed['scenario_id']}")
            print(f"Periodo: {parsed['days']} dias desde {parsed['start_date']}")
            print(f"Unidades espaciales: {len(parsed['spatial'])}")
            print(f"Clase de datos: SIMULATED")
            return 0

        result = run_scenario(args.config, args.output_root)
        print("CRUZA SIM CORE: ESCENARIO GENERADO")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    except (ScenarioValidationError, json.JSONDecodeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())