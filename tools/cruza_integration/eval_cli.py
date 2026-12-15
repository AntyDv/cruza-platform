from __future__ import annotations

import argparse
import json
import sys

from tools.cruza_integration.eval_adapter import IntegrationError, run_evaluation


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="cruza-eval",
        description="Compara baseline y ruta OR-Tools mediante SIM OPS, con procedencia."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Optimiza, simula baseline y optimizada, y compara KPI.")
    run.add_argument("--optimizer-config", required=True)
    run.add_argument("--ops-config", required=True)
    run.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        result = run_evaluation(args.optimizer_config, args.ops_config, args.out, sys.executable)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (IntegrationError, ValueError, OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())