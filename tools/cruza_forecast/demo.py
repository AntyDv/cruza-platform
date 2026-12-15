from __future__ import annotations

import csv
from pathlib import Path


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "series_id", "step", "value", "scenario_id", "seed",
        "generator_family", "generator_version", "data_class",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def create_demo_datasets(output_dir):
    out = Path(output_dir)
    g1, g2 = [], []
    # G1: smooth linear + periodic training family.
    # G2: piecewise trend + deterministic pulses, independent family.
    for series_index, series_id in enumerate(("district_A", "district_B", "district_C")):
        for step in range(1, 41):
            value = (
                80 + 13 * series_index + (1.8 + 0.25 * series_index) * step
                + 4.0 * ((step % 6) - 2.5)
            )
            g1.append({
                "series_id": series_id, "step": step, "value": round(max(0, value), 6),
                "scenario_id": "DEMO-G1", "seed": "1103",
                "generator_family": "smooth_linear_periodic",
                "generator_version": "demo-generator-1.0", "data_class": "SIMULATED",
            })

            pulse = 11 if step % 9 in (0, 1) else 0
            slope = (1.2 + 0.2 * series_index) if step <= 24 else (2.6 + 0.1 * series_index)
            g2_value = (
                90 + 10 * series_index + slope * step
                + 5.5 * ((step % 5) - 2) + pulse
            )
            g2.append({
                "series_id": series_id, "step": step, "value": round(max(0, g2_value), 6),
                "scenario_id": "DEMO-G2", "seed": "9917",
                "generator_family": "piecewise_pulse",
                "generator_version": "demo-generator-1.0", "data_class": "SIMULATED",
            })

    _write(out / "G1_train.csv", g1)
    _write(out / "G2_independent.csv", g2)
    return out / "G1_train.csv", out / "G2_independent.csv"