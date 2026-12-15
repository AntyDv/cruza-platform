from __future__ import annotations

import argparse
import json
import sys

from .ops_adapter import prepare_ops_package, run_ops_package


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="cruza-forecast-ops",
        description="Conecta FORECAST_SIMULATED con escenarios diarios de SIM OPS."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    prepare = commands.add_parser(
        "prepare-ops",
        help="Genera escenarios operacionales por cada step del pronostico."
    )
    prepare.add_argument("--forecast-csv", required=True)
    prepare.add_argument("--model-json", required=True)
    prepare.add_argument("--integration-manifest", required=True)
    prepare.add_argument("--base-ops-config", required=True)
    prepare.add_argument("--series-map")
    prepare.add_argument("--approval-json")
    prepare.add_argument("--out", required=True)

    run = commands.add_parser(
        "run-ops",
        help="Ejecuta el paquete solo si todas las demandas estan aprobadas."
    )
    run.add_argument("--package", required=True)
    run.add_argument("--output-root", default="data/simulated/operations_forecast")

    args = parser.parse_args()
    try:
        if args.command == "prepare-ops":
            result = prepare_ops_package(
                args.forecast_csv,
                args.model_json,
                args.integration_manifest,
                args.base_ops_config,
                args.out,
                series_map=args.series_map,
                approval_json=args.approval_json,
                python_executable=sys.executable,
            )
        else:
            result = run_ops_package(
                args.package,
                args.output_root,
                python_executable=sys.executable,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())