from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from .contracts import (
    ForecastContractError,
    SeriesPoint,
    load_dataset,
    validate_g1_g2,
)


def _group(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.series_id].append(row)
    for values in grouped.values():
        values.sort(key=lambda item: item.step)
    return dict(grouped)


def _linear_fit(points):
    if len(points) < 2:
        return 0.0, points[-1].value if points else 0.0
    xs = [float(p.step) for p in points]
    ys = [p.value for p in points]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    denom = sum((x - mean_x) ** 2 for x in xs)
    slope = 0.0 if denom == 0 else (
        sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom
    )
    intercept = mean_y - slope * mean_x
    return slope, intercept


def _mae(actual, predicted):
    return sum(abs(a - p) for a, p in zip(actual, predicted)) / len(actual)


def _wape(actual, predicted):
    denominator = sum(abs(x) for x in actual)
    return None if denominator == 0 else (
        sum(abs(a - p) for a, p in zip(actual, predicted)) / denominator
    )


def _quantile(values, q):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))
    return float(ordered[index])


def _write_csv(path, rows, fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def train_and_evaluate(g1_path, g2_path, output_dir, context_fraction=0.70):
    if not 0.50 <= context_fraction <= 0.90:
        raise ForecastContractError("context_fraction debe estar entre 0.50 y 0.90.")

    g1 = load_dataset(g1_path)
    g2 = load_dataset(g2_path)
    validate_g1_g2(g1, g2)
    train_groups = _group(g1)
    test_groups = _group(g2)

    coefficients = {}
    residuals = []
    for series_id, points in train_groups.items():
        if len(points) < 4:
            raise ForecastContractError(
                f"G1/{series_id}: se requieren al menos 4 observaciones."
            )
        slope, intercept = _linear_fit(points)
        coefficients[series_id] = {"slope": slope, "intercept": intercept}
        residuals.extend(
            abs(p.value - (intercept + slope * p.step)) for p in points
        )

    interval_radius = _quantile(residuals, 0.90)
    baseline_actual, baseline_pred = [], []
    trend_actual, trend_pred = [], []
    evaluation_rows = []
    context_rows_by_series = {}

    for series_id, points in test_groups.items():
        if len(points) < 5:
            raise ForecastContractError(
                f"G2/{series_id}: se requieren al menos 5 observaciones."
            )
        split = int(len(points) * context_fraction)
        split = max(3, min(len(points) - 1, split))
        context, holdout = points[:split], points[split:]
        context_rows_by_series[series_id] = context
        last = context[-1]
        slope = coefficients[series_id]["slope"]

        for point in holdout:
            naive = max(0.0, last.value)
            trend = max(0.0, last.value + slope * (point.step - last.step))
            baseline_actual.append(point.value)
            baseline_pred.append(naive)
            trend_actual.append(point.value)
            trend_pred.append(trend)
            evaluation_rows.append({
                "series_id": series_id,
                "step": point.step,
                "actual": round(point.value, 6),
                "baseline_naive": round(naive, 6),
                "candidate_linear_trend": round(trend, 6),
                "data_class": "SIMULATED",
                "evaluation_family": "G2",
            })

    baseline_mae = _mae(baseline_actual, baseline_pred)
    trend_mae = _mae(trend_actual, trend_pred)
    selected = "linear_trend" if trend_mae < baseline_mae else "naive_last"
    selected_mae = min(trend_mae, baseline_mae)

    # Stable ID: model definition + immutable input checksums.
    identity = {
        "version": "1.0.0",
        "g1_sha256": _sha256(g1_path),
        "g2_sha256": _sha256(g2_path),
        "context_fraction": context_fraction,
        "selected_model": selected,
        "coefficients": coefficients,
    }
    model_id = hashlib.sha256(
        json.dumps(identity, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    model = {
        "model_id": model_id,
        "version": "1.0.0",
        "selected_model": selected,
        "data_class": "SIMULATED",
        "forecast_class": "FORECAST_SIMULATED",
        "training_scenario": "G1",
        "evaluation_scenario": "G2",
        "context_fraction": context_fraction,
        "coefficients": coefficients,
        "interval_radius_p90": interval_radius,
        "metrics": {
            "baseline_naive_mae": baseline_mae,
            "candidate_linear_trend_mae": trend_mae,
            "selected_mae": selected_mae,
            "baseline_naive_wape": _wape(baseline_actual, baseline_pred),
            "candidate_linear_trend_wape": _wape(trend_actual, trend_pred),
            "evaluation_points": len(baseline_actual),
            "series_count": len(test_groups),
        },
        "input_hashes": {
            "g1_sha256": identity["g1_sha256"],
            "g2_sha256": identity["g2_sha256"],
        },
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "validation_scope": (
            "Validacion exclusivamente simulada G1/G2. "
            "No representa precision predictiva municipal real."
        ),
    }
    (out / "model.json").write_text(
        json.dumps(model, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out / "evaluation.json").write_text(
        json.dumps(model["metrics"], indent=2, ensure_ascii=False), encoding="utf-8"
    )
    _write_csv(
        out / "g2_evaluation.csv",
        evaluation_rows,
        ["series_id", "step", "actual", "baseline_naive",
         "candidate_linear_trend", "data_class", "evaluation_family"],
    )

    card = f"""# CRUZA FORECAST V1 — Model card

- Model ID: `{model_id}`
- Selected method: **{selected}**
- Training: G1 (SIMULATED)
- Independent evaluation: G2 (SIMULATED)
- Baseline naive MAE: `{baseline_mae:.6f}`
- Candidate linear-trend MAE: `{trend_mae:.6f}`
- Selected MAE: `{selected_mae:.6f}`
- Evaluation points: `{len(baseline_actual)}`
- Series: `{len(test_groups)}`
- P90 residual radius (G1): `{interval_radius:.6f}`

## Scope and limitations

All training and evaluation records are labelled `SIMULATED`. This result measures
robustness inside the configured virtual scenarios only. It is **not** evidence of
forecast accuracy for Ayacucho, San Juan Bautista, or Andrés Avelino Cáceres.
MINAM annual official estimates are not converted into daily or street-level demand.
No spatial distribution, daily observations, or municipal operating records are invented.

The baseline remains selected whenever the candidate does not beat it on G2.
"""
    (out / "model_card.md").write_text(card, encoding="utf-8")
    return model


def forecast(model_path, input_path, output_path, horizon):
    if horizon < 1 or horizon > 365:
        raise ForecastContractError("horizon debe estar entre 1 y 365.")
    model = json.loads(Path(model_path).read_text(encoding="utf-8"))
    if model.get("data_class") != "SIMULATED":
        raise ForecastContractError("El modelo no declara data_class=SIMULATED.")
    rows = load_dataset(input_path)
    grouped = _group(rows)
    output = []
    selected = model["selected_model"]

    for series_id, points in grouped.items():
        if series_id not in model["coefficients"]:
            raise ForecastContractError(
                f"No hay coeficientes entrenados para series_id={series_id}."
            )
        last = points[-1]
        slope = model["coefficients"][series_id]["slope"]
        for offset in range(1, horizon + 1):
            value = last.value
            if selected == "linear_trend":
                value = last.value + slope * offset
            value = max(0.0, value)
            radius = float(model.get("interval_radius_p90", 0.0))
            output.append({
                "series_id": series_id,
                "step": last.step + offset,
                "forecast": round(value, 6),
                "lower_p90": round(max(0.0, value - radius), 6),
                "upper_p90": round(value + radius, 6),
                "model_id": model["model_id"],
                "model_method": selected,
                "data_class": "FORECAST_SIMULATED",
                "source_data_class": "SIMULATED",
            })

    _write_csv(
        output_path, output,
        ["series_id", "step", "forecast", "lower_p90", "upper_p90",
         "model_id", "model_method", "data_class", "source_data_class"],
    )
    return output