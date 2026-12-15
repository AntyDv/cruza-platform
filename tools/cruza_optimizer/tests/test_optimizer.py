import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.cruza_optimizer.contracts import validate_scenario, ScenarioValidationError
from tools.cruza_optimizer.engine import optimize_scenario, OptimizationInfeasibleError


def evidence(ref):
    return {
        "origin_type": "HYPOTHESIS",
        "approval_ref": ref,
        "justification": "Fixture sintetico exclusivo para pruebas automatizadas.",
        "owner": "QA",
        "approved": True,
        "approved_by": "QA",
        "approved_at": "2026-12-15",
    }


def fixture():
    locations = ["DEPOT", "A", "B", "C"]
    travel = []
    for origin in locations:
        for destination in locations:
            if origin == destination:
                continue
            travel.append({
                "from_location_id": origin,
                "to_location_id": destination,
                "travel_minutes": 5,
                "distance_km": 1.0,
                "evidence": evidence(f"QA-LEG-{origin}-{destination}"),
            })
    return {
        "scenario_id": "optimizer-qa-v1",
        "description": "Escenario sintetico de pruebas; no representa un municipio.",
        "data_class": "SIMULATED",
        "solver": {"time_limit_seconds": 1},
        "vehicles": [
            {
                "vehicle_id": "V1", "start_location_id": "DEPOT", "end_location_id": "DEPOT",
                "capacity_t": 3, "shift_start_minute": 0, "shift_end_minute": 480,
                "capacity_evidence": evidence("QA-CAP-V1"),
                "shift_evidence": evidence("QA-SHIFT-V1"),
                "location_evidence": evidence("QA-LOC-V1"),
            },
            {
                "vehicle_id": "V2", "start_location_id": "DEPOT", "end_location_id": "DEPOT",
                "capacity_t": 3, "shift_start_minute": 0, "shift_end_minute": 480,
                "capacity_evidence": evidence("QA-CAP-V2"),
                "shift_evidence": evidence("QA-SHIFT-V2"),
                "location_evidence": evidence("QA-LOC-V2"),
            },
        ],
        "stops": [
            {
                "stop_id": "S1", "location_id": "A", "demand_t": 2,
                "service_minutes": 10,
                "demand_evidence": evidence("QA-DEMAND-S1"),
                "service_evidence": evidence("QA-SERVICE-S1"),
                "location_evidence": evidence("QA-LOCATION-S1"),
                "time_window": {"start_minute": 0, "end_minute": 300},
                "time_window_evidence": evidence("QA-WINDOW-S1"),
            },
            {
                "stop_id": "S2", "location_id": "B", "demand_t": 2,
                "service_minutes": 10,
                "demand_evidence": evidence("QA-DEMAND-S2"),
                "service_evidence": evidence("QA-SERVICE-S2"),
                "location_evidence": evidence("QA-LOCATION-S2"),
            },
            {
                "stop_id": "S3", "location_id": "C", "demand_t": 1,
                "service_minutes": 10,
                "demand_evidence": evidence("QA-DEMAND-S3"),
                "service_evidence": evidence("QA-SERVICE-S3"),
                "location_evidence": evidence("QA-LOCATION-S3"),
            },
        ],
        "travel_times": travel,
    }


class TestCruzaOptimizer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = fixture()
        self.config_path = self.root / "scenario.json"
        self.config_path.write_text(json.dumps(self.config), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_contract(self):
        parsed = validate_scenario(self.config)
        self.assertEqual(len(parsed["vehicles"]), 2)
        self.assertEqual(len(parsed["stops"]), 3)
        self.assertEqual(len(parsed["travel"]), 12)

    def test_rejects_incomplete_directed_matrix(self):
        bad = fixture()
        bad["travel_times"].pop()
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(bad)

    def test_rejects_unapproved_parameter(self):
        bad = fixture()
        bad["vehicles"][0]["capacity_evidence"]["approved"] = False
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(bad)

    def test_rejects_stop_above_entire_fleet_capacity(self):
        bad = fixture()
        bad["stops"][0]["demand_t"] = 4
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(bad)

    def test_rejects_duplicate_stop_id(self):
        bad = fixture()
        duplicate = dict(bad["stops"][0])
        bad["stops"].append(duplicate)
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(bad)

    def test_all_stops_assigned_once_and_capacity_respected(self):
        result = optimize_scenario(self.config_path, self.root / "out")
        with (Path(result["output_dir"]) / "optimized_routes.csv").open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        stop_ids = [row["stop_id"] for row in rows]
        self.assertCountEqual(stop_ids, ["S1", "S2", "S3"])
        self.assertEqual(len(stop_ids), len(set(stop_ids)))
        self.assertEqual(result["assigned_stops"], 3)
        self.assertEqual(result["unassigned_stops"], 0)
        with (Path(result["output_dir"]) / "vehicle_metrics.csv").open(encoding="utf-8") as handle:
            vehicles = list(csv.DictReader(handle))
        for vehicle in vehicles:
            self.assertLessEqual(float(vehicle["demand_t"]), float(vehicle["capacity_t"]) + 1e-9)

    def test_writes_manifest_summary_and_csv(self):
        result = optimize_scenario(self.config_path, self.root / "artifacts")
        output = Path(result["output_dir"])
        for name in ("optimized_routes.csv", "vehicle_metrics.csv", "optimization_summary.json", "optimization_manifest.json"):
            self.assertTrue((output / name).is_file(), name)
        manifest = json.loads((output / "optimization_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["data_class"], "SIMULATED")
        self.assertEqual(manifest["result_class"], "SIMULATED")
        self.assertEqual(len(manifest["input_sha256"]), 64)

    def test_run_id_is_deterministic_for_same_input(self):
        first = optimize_scenario(self.config_path, self.root / "run1")
        second = optimize_scenario(self.config_path, self.root / "run2")
        self.assertEqual(first["run_id"], second["run_id"])

    def test_rejects_window_outside_shift_horizon(self):
        bad = fixture()
        bad["stops"][0]["time_window"] = {"start_minute": 700, "end_minute": 710}
        bad_path = self.root / "infeasible.json"
        bad_path.write_text(json.dumps(bad), encoding="utf-8")
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(bad)


if __name__ == "__main__":
    unittest.main()