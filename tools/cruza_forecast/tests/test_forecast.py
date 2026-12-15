import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.cruza_forecast.contracts import (
    ForecastContractError, load_dataset, validate_g1_g2
)
from tools.cruza_forecast.demo import create_demo_datasets
from tools.cruza_forecast.engine import forecast, train_and_evaluate


class TestCruzaForecast(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.g1, self.g2 = create_demo_datasets(self.root / "input")

    def tearDown(self):
        self.tmp.cleanup()

    def test_demo_contracts_are_simulated(self):
        self.assertTrue(all(r.data_class == "SIMULATED" for r in load_dataset(self.g1)))
        self.assertTrue(all(r.data_class == "SIMULATED" for r in load_dataset(self.g2)))
        validate_g1_g2(load_dataset(self.g1), load_dataset(self.g2))

    def test_official_data_is_rejected(self):
        bad = self.root / "official.csv"
        bad.write_text(
            "series_id,step,value,scenario_id,seed,generator_family,generator_version,data_class\n"
            "A,1,10,S1,1,fam,v1,OFFICIAL_ESTIMATE\n",
            encoding="utf-8",
        )
        with self.assertRaises(ForecastContractError):
            load_dataset(bad)

    def test_negative_generation_is_rejected(self):
        bad = self.root / "negative.csv"
        bad.write_text(
            "series_id,step,value,scenario_id,seed,generator_family,generator_version,data_class\n"
            "A,1,-10,S1,1,fam,v1,SIMULATED\n",
            encoding="utf-8",
        )
        with self.assertRaises(ForecastContractError):
            load_dataset(bad)

    def test_duplicate_series_step_is_rejected(self):
        bad = self.root / "duplicate.csv"
        row = "A,1,10,S1,1,fam,v1,SIMULATED\n"
        bad.write_text(
            "series_id,step,value,scenario_id,seed,generator_family,generator_version,data_class\n"
            + row + row, encoding="utf-8"
        )
        with self.assertRaises(ForecastContractError):
            load_dataset(bad)

    def test_g1_g2_require_distinct_seed(self):
        rows1 = load_dataset(self.g1)
        rows2 = load_dataset(self.g2)
        altered = [
            type(r)(r.series_id, r.step, r.value, r.scenario_id, "1103",
                    r.generator_family, r.generator_version, r.data_class)
            for r in rows2
        ]
        with self.assertRaises(ForecastContractError):
            validate_g1_g2(rows1, altered)

    def test_g1_g2_allow_same_generator_family_for_sim_core(self):
        rows1 = load_dataset(self.g1)
        rows2 = load_dataset(self.g2)
        altered = [
            type(r)(r.series_id, r.step, r.value, r.scenario_id, r.seed,
                    rows1[0].generator_family, r.generator_version, r.data_class)
            for r in rows2
        ]
        validate_g1_g2(rows1, altered)

    def test_training_writes_model_card_and_evaluation(self):
        out = self.root / "trained"
        model = train_and_evaluate(self.g1, self.g2, out)
        self.assertEqual(model["data_class"], "SIMULATED")
        self.assertTrue((out / "model.json").exists())
        self.assertTrue((out / "model_card.md").exists())
        self.assertTrue((out / "g2_evaluation.csv").exists())

    def test_model_id_is_deterministic(self):
        a = train_and_evaluate(self.g1, self.g2, self.root / "a")
        b = train_and_evaluate(self.g1, self.g2, self.root / "b")
        self.assertEqual(a["model_id"], b["model_id"])

    def test_candidate_promoted_only_if_it_beats_baseline(self):
        model = train_and_evaluate(self.g1, self.g2, self.root / "trained")
        metrics = model["metrics"]
        if metrics["candidate_linear_trend_mae"] < metrics["baseline_naive_mae"]:
            self.assertEqual(model["selected_model"], "linear_trend")
        else:
            self.assertEqual(model["selected_model"], "naive_last")

    def test_forecast_is_labeled_and_horizon_is_respected(self):
        out = self.root / "trained"
        train_and_evaluate(self.g1, self.g2, out)
        target = self.root / "forecast.csv"
        rows = forecast(out / "model.json", self.g2, target, 9)
        self.assertEqual(len(rows), 27)
        self.assertTrue(all(r["data_class"] == "FORECAST_SIMULATED" for r in rows))
        self.assertTrue(target.exists())

    def test_invalid_horizon_is_rejected(self):
        out = self.root / "trained"
        train_and_evaluate(self.g1, self.g2, out)
        with self.assertRaises(ForecastContractError):
            forecast(out / "model.json", self.g2, self.root / "bad.csv", 0)


if __name__ == "__main__":
    unittest.main()