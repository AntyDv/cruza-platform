import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_ROOT.parents[1]))

from tools.cruza_sim_ops.contracts import validate_scenario, ScenarioValidationError
from tools.cruza_sim_ops.engine import run_simulation


def evidence():
    return {
        "origin_type": "HYPOTHESIS",
        "approval_ref": "QA-FIXTURE-01",
        "justification": "Dato sintetico exclusivo para pruebas automatizadas.",
        "owner": "QA",
        "approved": True,
        "approved_by": "QA",
        "approved_at": "2026-12-15",
    }


def travel(origin, destination, minutes, km=1):
    return {
        "from_location_id": origin,
        "to_location_id": destination,
        "travel_minutes": minutes,
        "distance_km": km,
        "evidence": evidence(),
    }


def valid_config():
    return {
        "scenario_id": "ops-test",
        "description": "Fixture sintetico; no representa una operacion real.",
        "data_class": "SIMULATED",
        "seed": 17,
        "simulation": {"max_time_minutes": 1440},
        "vehicles": [{
            "vehicle_id": "V1",
            "capacity_t": 5,
            "start_location_id": "DEPOT",
            "disposal_facility_id": "F1",
            "shift_minutes": 480,
            "evidence": evidence(),
        }],
        "facilities": [{
            "facility_id": "F1",
            "location_id": "PLANT",
            "unload_minutes": 10,
            "unloading_bays": 1,
            "evidence": evidence(),
        }],
        "stops": [
            {
                "stop_id": "S1", "location_id": "S1",
                "demand_t": 3, "service_minutes": 5,
                "evidence": evidence(),
            },
            {
                "stop_id": "S2", "location_id": "S2",
                "demand_t": 3, "service_minutes": 5,
                "evidence": evidence(),
            },
        ],
        "routes": [{"vehicle_id": "V1", "stop_ids": ["S1", "S2"]}],
        "travel_times": [
            travel("DEPOT", "S1", 5, 2),
            travel("S1", "S2", 4, 1),
            travel("S2", "DEPOT", 6, 2),
            travel("S1", "PLANT", 3, 1),
            travel("S2", "PLANT", 3, 1),
            travel("DEPOT", "PLANT", 4, 2),
            travel("PLANT", "DEPOT", 4, 2),
            travel("PLANT", "S1", 3, 1),
            travel("PLANT", "S2", 3, 1),
        ],
    }


class TestCruzaSimOps(unittest.TestCase):
    def test_valid_contract(self):
        parsed = validate_scenario(valid_config())
        self.assertEqual(len(parsed["vehicles"]), 1)
        self.assertEqual(len(parsed["stops"]), 2)

    def test_capacity_overflow_is_rejected(self):
        config = valid_config()
        config["stops"][0]["demand_t"] = 6
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_missing_route_leg_is_rejected(self):
        config = valid_config()
        config["travel_times"] = [
            leg for leg in config["travel_times"]
            if not (
                leg["from_location_id"] == "PLANT"
                and leg["to_location_id"] == "S2"
            )
        ]
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_every_stop_must_be_assigned_once(self):
        config = valid_config()
        config["routes"][0]["stop_ids"] = ["S1"]
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_unapproved_input_is_rejected(self):
        config = valid_config()
        config["vehicles"][0]["evidence"]["approved"] = False
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_simulation_conserves_demand_and_unloads_for_capacity(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "scenario.json"
            config_path.write_text(json.dumps(valid_config()), encoding="utf-8")
            result = run_simulation(config_path, Path(tmp) / "out")
            output = Path(result["output_dir"])
            manifest = json.loads(
                (output / "run_manifest.json").read_text(encoding="utf-8")
            )
            self.assertTrue(manifest["demand_balance_ok"])
            self.assertEqual(manifest["total_demand_t"], "6")
            self.assertEqual(manifest["total_collected_t"], "6")
            self.assertEqual(manifest["data_class"], "SIMULATED")
            self.assertEqual(manifest["vehicles"], 1)
            self.assertEqual(manifest["stops"], 2)

            events = (output / "events.csv").read_text(encoding="utf-8-sig")
            self.assertIn("UNLOAD_START", events)
            self.assertIn("COLLECTION_COMPLETE", events)

    def test_same_configuration_produces_same_run_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "scenario.json"
            config_path.write_text(json.dumps(valid_config()), encoding="utf-8")
            first = run_simulation(config_path, Path(tmp) / "out1")
            second = run_simulation(config_path, Path(tmp) / "out2")
            self.assertEqual(first["run_id"], second["run_id"])

    def test_route_is_completed_and_outputs_are_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "scenario.json"
            config_path.write_text(json.dumps(valid_config()), encoding="utf-8")
            result = run_simulation(config_path, Path(tmp) / "out")
            output = Path(result["output_dir"])
            for filename in (
                "events.csv", "stop_results.csv", "vehicle_kpis.csv",
                "facility_kpis.csv", "run_manifest.json",
            ):
                self.assertTrue((output / filename).exists(), filename)


if __name__ == "__main__":
    unittest.main()