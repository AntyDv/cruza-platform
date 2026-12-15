import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import date
from decimal import Decimal
from pathlib import Path
import json

MODULE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_ROOT.parents[1]))

from tools.cruza_sim_core.contracts import validate_scenario, ScenarioValidationError
from tools.cruza_sim_core.generator import build_rows, run_scenario


def evidence(value_min, value_max):
    return {
        "origin_type": "HYPOTHESIS",
        "approval_ref": "TEST-APPROVAL-001",
        "justification": "Fixture sintetico exclusivo para pruebas automatizadas.",
        "owner": "QA",
        "approved": True,
        "approved_by": "QA",
        "approved_at": "2026-12-15",
        "sensitivity": {"min": value_min, "max": value_max},
    }


def valid_config():
    return {
        "scenario_id": "test-scenario",
        "description": "Fixture sintetico de pruebas; no representa un distrito real.",
        "geography": "TEST_ONLY",
        "data_class": "SIMULATED",
        "seed": 42,
        "period": {"start_date": "2026-12-15", "days": 2},
        "demand": {
            "total_quantity": {
                "value": 10,
                "unit": "t",
                "evidence": evidence(1, 20),
            },
            "temporal_weights": [
                {"day_index": 0, "weight": 0.4, "evidence": evidence(0, 1)},
                {"day_index": 1, "weight": 0.6, "evidence": evidence(0, 1)},
            ],
            "spatial_weights": [
                {"unit_id": "TEST-UNIT-A", "weight": 0.25, "evidence": evidence(0, 1)},
                {"unit_id": "TEST-UNIT-B", "weight": 0.75, "evidence": evidence(0, 1)},
            ],
        },
    }


class TestCruzaSimCore(unittest.TestCase):
    def test_valid_contract(self):
        parsed = validate_scenario(valid_config())
        self.assertEqual(parsed["scenario_id"], "test-scenario")
        self.assertEqual(parsed["days"], 2)

    def test_unapproved_parameter_is_rejected(self):
        config = valid_config()
        config["demand"]["total_quantity"]["evidence"]["approved"] = False
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_weights_must_sum_to_one(self):
        config = valid_config()
        config["demand"]["spatial_weights"][0]["weight"] = 0.2
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_every_day_must_have_temporal_weight(self):
        config = valid_config()
        config["demand"]["temporal_weights"].pop()
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_generation_conserves_total(self):
        rows = build_rows(valid_config())
        total = sum(Decimal(row["quantity"]) for row in rows)
        self.assertEqual(total, Decimal("10.000000"))
        self.assertTrue(all(row["data_class"] == "SIMULATED" for row in rows))
        self.assertEqual(len(rows), 4)

    def test_generation_is_deterministic(self):
        first = build_rows(valid_config())
        second = build_rows(valid_config())
        self.assertEqual(first, second)

    def test_run_writes_manifest_and_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "scenario.json"
            config_path.write_text(json.dumps(valid_config()), encoding="utf-8")
            result = run_scenario(config_path, Path(tmp) / "out")
            output = Path(result["output_dir"])
            self.assertTrue((output / "virtual_demand.csv").exists())
            self.assertTrue((output / "run_manifest.json").exists())
            manifest = json.loads((output / "run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["data_class"], "SIMULATED")
            self.assertEqual(manifest["total_quantity"], "10.000000")


if __name__ == "__main__":
    unittest.main()