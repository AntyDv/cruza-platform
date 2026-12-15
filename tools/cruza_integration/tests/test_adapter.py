import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.cruza_integration.adapter import (
    IntegrationContractError, convert_run, prepare_pair
)


def make_run(root, scenario, seed, family="cruza-sim-core/1.0.0",
             days=6, units=("BLOCK_A", "BLOCK_B"), data_class="SIMULATED",
             unit="t", folder=None):
    # scenario_id is metadata; folder is a unique physical run directory.
    run = root / (folder or scenario)
    run.mkdir(parents=True, exist_ok=True)
    config = {
        "scenario_id": scenario,
        "data_class": data_class,
        "seed": seed,
        "demand": {"total_quantity": {"unit": unit}},
    }
    manifest = {
        "scenario_id": scenario,
        "run_id": f"{scenario}-run",
        "seed": seed,
        "generator_version": family,
        "data_class": data_class,
        "random_perturbation": False,
        "outputs": {"demand": "virtual_demand.csv"},
    }
    (run / "scenario_config.json").write_text(json.dumps(config), encoding="utf-8")
    (run / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with (run / "virtual_demand.csv").open("w", newline="", encoding="utf-8") as f:
        fields = [
            "scenario_id", "run_id", "seed", "generator_version", "data_class",
            "date", "day_index", "spatial_unit_id", "quantity", "unit",
            "temporal_weight", "spatial_weight",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for day in range(days):
            for i, spatial in enumerate(units):
                writer.writerow({
                    "scenario_id": scenario, "run_id": f"{scenario}-run",
                    "seed": seed, "generator_version": family,
                    "data_class": data_class, "date": f"2026-12-{day+1:02}",
                    "day_index": day, "spatial_unit_id": spatial,
                    "quantity": 1.0 + day * (i + 1),
                    "unit": unit, "temporal_weight": 1 / days,
                    "spatial_weight": 1 / len(units),
                })
    return run


class TestSimCoreForecastAdapter(unittest.TestCase):
    def test_converts_core_contract_to_forecast_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = make_run(root, "G1", 101)
            result = convert_run(run, root / "G1.csv")
            self.assertEqual(result["records"], 12)
            self.assertEqual(result["series_count"], 2)

    def test_prepares_pair_from_same_core_generator_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            g1 = make_run(root, "G1", 101)
            g2 = make_run(root, "G2", 202)
            result = prepare_pair(g1, g2, root / "pair")
            self.assertEqual(result["data_class"], "SIMULATED")
            self.assertEqual(result["g1"]["scenario_id"], "G1")
            self.assertEqual(result["g2"]["scenario_id"], "G2")

    def test_rejects_same_scenario(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Separate physical runs, intentionally sharing the same scenario_id.
            g1 = make_run(root, "SAME", 101, folder="run_g1")
            g2 = make_run(root, "SAME", 202, folder="run_g2")
            with self.assertRaises(IntegrationContractError):
                prepare_pair(g1, g2, root / "pair")

    def test_rejects_same_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            g1 = make_run(root, "G1", 101)
            g2 = make_run(root, "G2", 101)
            with self.assertRaises(IntegrationContractError):
                prepare_pair(g1, g2, root / "pair")

    def test_rejects_non_simulated_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = make_run(root, "G1", 101, data_class="OFFICIAL_ESTIMATED")
            with self.assertRaises(IntegrationContractError):
                convert_run(run, root / "G1.csv")

    def test_rejects_non_tonne_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = make_run(root, "G1", 101, unit="kg")
            with self.assertRaises(IntegrationContractError):
                convert_run(run, root / "G1.csv")

    def test_rejects_insufficient_temporal_depth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            g1 = make_run(root, "G1", 101, days=3)
            g2 = make_run(root, "G2", 202, days=6)
            with self.assertRaises(IntegrationContractError):
                prepare_pair(g1, g2, root / "pair")


if __name__ == "__main__":
    unittest.main()