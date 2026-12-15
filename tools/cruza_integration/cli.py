from __future__ import annotations

import argparse
import json
from pathlib import Path

from .adapter import prepare_pair
from tools.cruza_forecast.engine import train_and_evaluate


def main():
    parser = argparse.ArgumentParser(
        prog="cruza-integration",
        description="Adaptadores trazables SIM CORE -> FORECAST -> SIM OPS."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    prepare = sub.add_parser("prepare-forecast")
    prepare.add_argument("--g1-run", required=True)
    prepare.add_argument("--g2-run", required=True)
    prepare.add_argument("--out", required=True)

    train = sub.add_parser("train-forecast")
    train.add_argument("--g1-run", required=True)
    train.add_argument("--g2-run", required=True)
    train.add_argument("--out", required=True)

    args = parser.parse_args()
    if args.command == "prepare-forecast":
        result = prepare_pair(args.g1_run, args.g2_run, args.out)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    out = Path(args.out)
    inputs = out / "inputs"
    pair = prepare_pair(args.g1_run, args.g2_run, inputs)
    model = train_and_evaluate(
        inputs / "G1_train.csv",
        inputs / "G2_independent.csv",
        out / "model",
    )
    print(json.dumps({
        "status": "PASS",
        "integration_manifest": str(inputs / "integration_manifest.json"),
        "model_id": model["model_id"],
        "selected_model": model["selected_model"],
        "metrics": model["metrics"],
        "model_card": str(out / "model" / "model_card.md"),
        "data_class": "SIMULATED",
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()