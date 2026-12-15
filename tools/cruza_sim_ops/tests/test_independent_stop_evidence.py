import unittest
from copy import deepcopy
from pathlib import Path
import sys

MODULE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_ROOT.parents[1]))

from tools.cruza_sim_ops.contracts import validate_scenario, ScenarioValidationError


def evidence():
    return {
        "origin_type": "HYPOTHESIS",
        "approval_ref": "QA-EVIDENCE-01",
        "justification": "Fixture sintetico exclusivo para pruebas.",
        "owner": "QA",
        "approved": True,
        "approved_by": "QA",
        "approved_at": "2026-12-15",
    }


class TestIndependentStopEvidence(unittest.TestCase):
    def _base(self):
        # Reuse the canonical SIM OPS fixture from the existing test module.
        from tools.cruza_sim_ops.tests.test_sim_ops import valid_config
        return valid_config()

    def test_rejects_unapproved_forecast_demand_evidence(self):
        config = self._base()
        config["stops"][0]["demand_evidence"] = evidence()
        config["stops"][0]["service_evidence"] = deepcopy(config["stops"][0]["evidence"])
        config["stops"][0]["demand_evidence"]["approved"] = False
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_rejects_unapproved_service_evidence(self):
        config = self._base()
        config["stops"][0]["demand_evidence"] = evidence()
        config["stops"][0]["service_evidence"] = evidence()
        config["stops"][0]["service_evidence"]["approved"] = False
        with self.assertRaises(ScenarioValidationError):
            validate_scenario(config)

    def test_accepts_separate_approved_demand_and_service_evidence(self):
        config = self._base()
        config["stops"][0]["demand_evidence"] = evidence()
        config["stops"][0]["service_evidence"] = evidence()
        parsed = validate_scenario(config)
        self.assertEqual(len(parsed["stops"]), 2)


if __name__ == "__main__":
    unittest.main()