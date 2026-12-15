from __future__ import annotations

import argparse
import json
from pathlib import Path

from .demo import create_demo_datasets
from .engine import forecast, train_and_evaluate


def main():
    parser = argparse.ArgumentParser(
        prog="cruza-forecast",
        description="CRUZA FORECAST V1 — validacion G1/G2 exclusivamente SIMULATED.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    train = sub.add_parser("train", help="Entrena en G1 y evalua en G2.")
    train.add_argument("--g1", required=True)
    train.add_argument("--g2", required=True)
    train.add_argument("--out", required=True)
    train.add_argument("--context-fraction", type=float, default=0.70)

    predict = sub.add_parser("forecast", help="Genera horizonte futuro simulado.")
    predict.add_argument("--model", required=True)
    predict.add_argument("--input", required=True)
    predict.add_argument("--horizon", type=int, required=True)
    predict.add_argument("--out", required=True)

    demo = sub.add_parser("demo", help="Genera fixtures G1/G2 y ejecuta el pipeline.")
    demo.add_argument("--out", required=True)
    demo.add_argument("--horizon", type=int, default=7)

    args = parser.parse_args()
    if args.command == "train":
        model = train_and_evaluate(
            args.g1, args.g2, args.out, args.context_fraction
        )
        print(json.dumps({
            "status": "PASS",
            "model_id": model["model_id"],
            "selected_model": model["selected_model"],
            "metrics": model["metrics"],
            "label": "SIMULATED",
            "model_card": str(Path(args.out) / "model_card.md"),
        }, indent=2, ensure_ascii=False))
    elif args.command == "forecast":
        rows = forecast(args.model, args.input, args.out, args.horizon)
        print(f"FORECAST_SIMULATED: {len(rows)} filas -> {args.out}")
    else:
        out = Path(args.out)
        g1, g2 = create_demo_datasets(out / "inputs")
        model = train_and_evaluate(g1, g2, out / "training")
        rows = forecast(
            out / "training" / "model.json", g2,
            out / "forecast_g2.csv", args.horizon
        )
        print(json.dumps({
            "status": "PASS",
            "model_id": model["model_id"],
            "selected_model": model["selected_model"],
            "metrics": model["metrics"],
            "forecast_rows": len(rows),
            "output": str(out.resolve()),
            "label": "SIMULATED",
        }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()