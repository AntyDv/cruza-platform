import json
import tempfile
import unittest
from pathlib import Path

from tools.cruza_integration.eval_adapter import IntegrationError, run_evaluation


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


def opt_leg(a, b, minutes, km):
    return {
        "from_location_id": a, "to_location_id": b,
        "travel_minutes": minutes, "distance_km": km,
        "evidence": evidence(f"OPT-{a}-{b}"),
    }


def ops_leg(a, b, minutes, km):
    return {
        "from_location_id": a, "to_location_id": b,
        "travel_minutes": minutes, "distance_km": km,
        "evidence": evidence(f"OPS-{a}-{b}"),
    }


def fixtures(root):
    optimizer = {
        "scenario_id": "qa-opt", "description": "Fixture virtual QA.",
        "data_class": "SIMULATED", "solver": {"time_limit_seconds": 1},
        "vehicles": [{
            "vehicle_id": "V1", "start_location_id": "DEPOT", "end_location_id": "PLANT",
            "capacity_t": 5, "shift_start_minute": 0, "shift_end_minute": 480,
            "capacity_evidence": evidence("CAP"), "shift_evidence": evidence("SHIFT"),
            "location_evidence": evidence("VEH-LOC"),
        }],
        "stops": [
            {"stop_id": "STOP_A", "location_id": "STOP_A", "demand_t": 2, "service_minutes": 5,
             "demand_evidence": evidence("DEM-A"), "service_evidence": evidence("SERV-A"), "location_evidence": evidence("LOC-A")},
            {"stop_id": "STOP_B", "location_id": "STOP_B", "demand_t": 2, "service_minutes": 5,
             "demand_evidence": evidence("DEM-B"), "service_evidence": evidence("SERV-B"), "location_evidence": evidence("LOC-B")},
        ],
        "travel_times": [
            opt_leg("DEPOT", "STOP_A", 5, 2), opt_leg("DEPOT", "STOP_B", 6, 3), opt_leg("DEPOT", "PLANT", 4, 2),
            opt_leg("STOP_A", "DEPOT", 5, 2), opt_leg("STOP_A", "STOP_B", 4, 1), opt_leg("STOP_A", "PLANT", 3, 1),
            opt_leg("STOP_B", "DEPOT", 6, 3), opt_leg("STOP_B", "STOP_A", 4, 1), opt_leg("STOP_B", "PLANT", 3, 1),
            opt_leg("PLANT", "DEPOT", 4, 2), opt_leg("PLANT", "STOP_A", 3, 1), opt_leg("PLANT", "STOP_B", 3, 1),
        ],
    }
    ops = {
        "scenario_id": "qa-ops", "description": "Fixture virtual QA.",
        "data_class": "SIMULATED", "seed": 7,
        "simulation": {"max_time_minutes": 1440},
        "vehicles": [{
            "vehicle_id": "V1", "capacity_t": 5, "start_location_id": "DEPOT",
            "disposal_facility_id": "F1", "shift_minutes": 480,
            "evidence": evidence("OPS-VEH"),
        }],
        "facilities": [{
            "facility_id": "F1", "location_id": "PLANT", "unload_minutes": 10,
            "unloading_bays": 1, "evidence": evidence("FAC"),
        }],
        "stops": [
            {"stop_id": "STOP_A", "location_id": "STOP_A", "demand_t": 2, "service_minutes": 5, "evidence": evidence("OPS-A")},
            {"stop_id": "STOP_B", "location_id": "STOP_B", "demand_t": 2, "service_minutes": 5, "evidence": evidence("OPS-B")},
        ],
        "routes": [{"vehicle_id": "V1", "stop_ids": ["STOP_A", "STOP_B"]}],
        "travel_times": [
            ops_leg("DEPOT", "STOP_A", 5, 2), ops_leg("DEPOT", "STOP_B", 6, 3),
            ops_leg("STOP_A", "DEPOT", 5, 2), ops_leg("STOP_B", "DEPOT", 6, 3),
            ops_leg("STOP_A", "STOP_B", 4, 1), ops_leg("STOP_B", "STOP_A", 4, 1),
            ops_leg("DEPOT", "PLANT", 4, 2), ops_leg("PLANT", "DEPOT", 4, 2),
            ops_leg("STOP_A", "PLANT", 3, 1), ops_leg("STOP_B", "PLANT", 3, 1),
            ops_leg("PLANT", "STOP_A", 3, 1), ops_leg("PLANT", "STOP_B", 3, 1),
        ],
    }
    optimizer_path = root / "optimizer.json"
    ops_path = root / "ops.json"
    optimizer_path.write_text(json.dumps(optimizer), encoding="utf-8")
    ops_path.write_text(json.dumps(ops), encoding="utf-8")
    return optimizer, ops, optimizer_path, ops_path


class TestCruzaEvalAdapter(unittest.TestCase):
    def test_end_to_end_creates_optimizer_and_two_simulations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, _, optimizer_path, ops_path = fixtures(root)
            result = run_evaluation(optimizer_path, ops_path, root / "out")
            out = Path(result["output_dir"])
            self.assertEqual(result["status"], "PASS")
            self.assertTrue((out / "optimizer" / "optimized_routes.csv").is_file())
            self.assertTrue((out / "sim_ops_baseline").is_dir())
            self.assertTrue((out / "sim_ops_optimized").is_dir())
            self.assertTrue((out / "evaluation_report.md").is_file())
            self.assertTrue((out / "evaluation_manifest.json").is_file())
            self.assertTrue(result["demand_balance_ok"])

    def test_rejects_demand_mismatch_between_engines(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            optimizer, _, optimizer_path, ops_path = fixtures(root)
            optimizer["stops"][0]["demand_t"] = 3
            optimizer_path.write_text(json.dumps(optimizer), encoding="utf-8")
            with self.assertRaises(IntegrationError):
                run_evaluation(optimizer_path, ops_path, root / "out")

    def test_rejects_capacity_mismatch_between_engines(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, ops, optimizer_path, ops_path = fixtures(root)
            ops["vehicles"][0]["capacity_t"] = 4
            ops_path.write_text(json.dumps(ops), encoding="utf-8")
            with self.assertRaises(IntegrationError):
                run_evaluation(optimizer_path, ops_path, root / "out")

    def test_rejects_different_travel_cost_for_same_directed_leg(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, ops, optimizer_path, ops_path = fixtures(root)
            for leg in ops["travel_times"]:
                if leg["from_location_id"] == "DEPOT" and leg["to_location_id"] in {"STOP_A", "STOP_B"}:
                    leg["travel_minutes"] = 99
            ops_path.write_text(json.dumps(ops), encoding="utf-8")
            # The first leg must leave the depot for one of these stops.
            with self.assertRaises(IntegrationError):
                run_evaluation(optimizer_path, ops_path, root / "out")


if __name__ == "__main__":
    unittest.main()