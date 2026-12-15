import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.cruza_integration.ops_adapter import (
    ForecastOpsError, prepare_ops_package, run_ops_package
)


def evidence(ref="QA-SOURCE"):
    return {
        "origin_type": "SOURCE",
        "origin_ref": ref,
        "justification": "Fixture sintetico de pruebas automatizadas.",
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
        "evidence": evidence(f"QA-ROUTE-{origin}-{destination}"),
    }


def base_ops_config():
    return {
        "scenario_id": "ops-base",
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
            "evidence": evidence("QA-VEHICLE"),
        }],
        "facilities": [{
            "facility_id": "F1",
            "location_id": "PLANT",
            "unload_minutes": 10,
            "unloading_bays": 1,
            "evidence": evidence("QA-FACILITY"),
        }],
        "stops": [
            {
                "stop_id": "STOP_A", "location_id": "STOP_A",
                "demand_t": 1, "service_minutes": 5,
                "evidence": evidence("QA-SERVICE-A"),
            },
            {
                "stop_id": "STOP_B", "location_id": "STOP_B",
                "demand_t": 1, "service_minutes": 5,
                "evidence": evidence("QA-SERVICE-B"),
            },
        ],
        "routes": [{"vehicle_id": "V1", "stop_ids": ["STOP_A", "STOP_B"]}],
        "travel_times": [
            travel("DEPOT", "STOP_A", 5, 2),
            travel("STOP_A", "STOP_B", 4, 1),
            travel("STOP_B", "DEPOT", 6, 2),
            travel("STOP_A", "PLANT", 3, 1),
            travel("STOP_B", "PLANT", 3, 1),
            travel("DEPOT", "PLANT", 4, 2),
            travel("PLANT", "DEPOT", 4, 2),
            travel("PLANT", "STOP_A", 3, 1),
            travel("PLANT", "STOP_B", 3, 1),
        ],
    }


def write_inputs(root):
    forecast = root / "forecast.csv"
    with forecast.open("w", newline="", encoding="utf-8") as handle:
        fields = [
            "series_id", "step", "forecast", "lower_p90", "upper_p90",
            "model_id", "model_method", "data_class", "source_data_class",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for step, a, b in ((41, 2.0, 2.5), (42, 2.2, 2.7)):
            for series, value in (("AREA_A", a), ("AREA_B", b)):
                writer.writerow({
                    "series_id": series, "step": step, "forecast": value,
                    "lower_p90": max(0, value - 0.2), "upper_p90": value + 0.2,
                    "model_id": "model-qa-001", "model_method": "linear_trend",
                    "data_class": "FORECAST_SIMULATED",
                    "source_data_class": "SIMULATED",
                })

    model = root / "model.json"
    model.write_text(json.dumps({
        "model_id": "model-qa-001",
        "data_class": "SIMULATED",
        "forecast_class": "FORECAST_SIMULATED",
        "selected_model": "linear_trend",
        "coefficients": {"AREA_A": {"slope": 0.1}, "AREA_B": {"slope": 0.1}},
    }), encoding="utf-8")

    integration = root / "integration_manifest.json"
    integration.write_text(json.dumps({
        "data_class": "SIMULATED",
        "g1": {"data_class": "SIMULATED", "unit": "t"},
        "g2": {"data_class": "SIMULATED", "unit": "t"},
    }), encoding="utf-8")

    base = root / "base_ops.json"
    base.write_text(json.dumps(base_ops_config()), encoding="utf-8")

    approval = root / "approval.json"
    approval.write_text(json.dumps({
        "approval_ref": "QA-APPROVAL-001",
        "justification": "Autorizacion sintetica exclusiva para pruebas.",
        "owner": "QA",
        "approved": True,
        "approved_by": "QA",
        "approved_at": "2026-12-15",
    }), encoding="utf-8")

    mapping = root / "series_map.json"
    mapping.write_text(json.dumps({
        "AREA_A": "STOP_A",
        "AREA_B": "STOP_B",
    }), encoding="utf-8")
    return forecast, model, integration, base, approval, mapping


class TestForecastOpsAdapter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.forecast, self.model, self.integration, self.base, self.approval, self.mapping = write_inputs(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_builds_one_ops_scenario_per_forecast_step(self):
        package = self.root / "package"
        result = prepare_ops_package(
            self.forecast, self.model, self.integration, self.base, package,
            series_map=self.mapping, approval_json=self.approval,
            python_executable=sys.executable,
        )
        self.assertEqual(result["status"], "READY_FOR_EXECUTION")
        self.assertEqual(len(result["steps"]), 2)
        first = json.loads(Path(result["steps"][0]["config"]).read_text(encoding="utf-8"))
        stops = {item["stop_id"]: item for item in first["stops"]}
        self.assertEqual(stops["STOP_A"]["demand_t"], 2.0)
        self.assertEqual(stops["STOP_B"]["demand_t"], 2.5)
        self.assertEqual(
            stops["STOP_A"]["service_evidence"]["origin_ref"],
            "QA-SERVICE-A",
        )
        self.assertIn("model-qa-001", stops["STOP_A"]["demand_evidence"]["origin_ref"])

    def test_unapproved_package_is_blocked_from_execution(self):
        package = self.root / "pending"
        result = prepare_ops_package(
            self.forecast, self.model, self.integration, self.base, package,
            series_map=self.mapping, python_executable=sys.executable,
        )
        self.assertEqual(result["status"], "PENDING_APPROVAL")
        with self.assertRaises(ForecastOpsError):
            run_ops_package(package, self.root / "runs", python_executable=sys.executable)

    def test_rejects_spatial_mapping_that_does_not_cover_all_stops(self):
        bad_map = self.root / "bad_map.json"
        bad_map.write_text(json.dumps({"AREA_A": "STOP_A"}), encoding="utf-8")
        with self.assertRaises(ForecastOpsError):
            prepare_ops_package(
                self.forecast, self.model, self.integration, self.base,
                self.root / "bad_package", series_map=bad_map,
                approval_json=self.approval, python_executable=sys.executable,
            )

    def test_rejects_forecast_from_another_model(self):
        rows = list(csv.DictReader(self.forecast.open(encoding="utf-8")))
        rows[0]["model_id"] = "other-model"
        with self.forecast.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        with self.assertRaises(ForecastOpsError):
            prepare_ops_package(
                self.forecast, self.model, self.integration, self.base,
                self.root / "bad_model", series_map=self.mapping,
                approval_json=self.approval, python_executable=sys.executable,
            )

    def test_executes_batch_and_writes_forecast_provenance(self):
        package = self.root / "ready"
        prepare_ops_package(
            self.forecast, self.model, self.integration, self.base, package,
            series_map=self.mapping, approval_json=self.approval,
            python_executable=sys.executable,
        )
        report = run_ops_package(
            package, self.root / "operations", python_executable=sys.executable
        )
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(len(report["runs"]), 2)
        for item in report["runs"]:
            provenance = Path(item["output_dir"]) / "forecast_provenance.json"
            self.assertTrue(provenance.is_file())
            data = json.loads(provenance.read_text(encoding="utf-8"))
            self.assertEqual(data["forecast_class"], "FORECAST_SIMULATED")


if __name__ == "__main__":
    unittest.main()