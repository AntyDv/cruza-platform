from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .contracts import validate_scenario
from .engine import OptimizationInfeasibleError, optimize_scenario


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="cruza-optimizer",
        description="Optimizador CVRP/VRPTW trazable para CRUZA."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate", help="Valida el contrato y la matriz vial.")
    validate.add_argument("--config", required=True)

    run = commands.add_parser("run", help="Optimiza y exporta rutas y metricas.")
    run.add_argument("--config", required=True)
    run.add_argument("--out", required=True)

    args = parser.parse_args()
    try:
        if args.command == "validate":
            config = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
            parsed = validate_scenario(config)
            result = {
                "status": "PASS",
                "scenario_id": parsed["scenario_id"],
                "data_class": parsed["data_class"],
                "vehicles": len(parsed["vehicles"]),
                "stops": len(parsed["stops"]),
                "directed_legs": len(parsed["travel"]),
                "locations": len(parsed["locations"]),
            }
        else:
            result = optimize_scenario(args.config, args.out)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())