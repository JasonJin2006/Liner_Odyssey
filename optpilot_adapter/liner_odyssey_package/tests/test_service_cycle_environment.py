from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = PACKAGE_ROOT.parents[1]
ENV_ROOT = PACKAGE_ROOT / "environments" / "service_cycle"
sys.path.insert(0, str(PROJECT_ROOT / "backend"))
sys.path.insert(0, str(ENV_ROOT))

from evaluator import evaluate  # noqa: E402
from service_model import evaluate_service_cycle  # noqa: E402


SETTINGS = {
    "route_id": "AE1",
    "vessel_imo": "9839430",
    "fuel_price_per_ton": 600.0,
    "carbon_price_per_ton": 90.0,
    "freight_rate_per_teu": 1325.0,
    "reliability_target": 0.90,
    "cases": [
        {
            "id": "normal",
            "weight": 0.6,
            "congestion_multiplier": 1.0,
            "demand_growth_pct": 4.2,
            "disruption_type": "none",
            "disruption_severity": 0.0,
        },
        {
            "id": "congested",
            "weight": 0.4,
            "congestion_multiplier": 1.5,
            "demand_growth_pct": 8.0,
            "disruption_type": "port_congestion",
            "disruption_severity": 0.6,
        },
    ],
}


class ServiceCycleEnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.baseline = {
            "speed_knots": 18.0,
            "schedule_buffer_hours": 24.0,
            "capacity_commitment_ratio": 0.82,
            "recovery_speed_increment_knots": 1.0,
        }

    def test_environment_returns_stable_raw_metrics_and_case_evidence(self):
        first = evaluate_service_cycle(self.baseline, SETTINGS)
        second = evaluate_service_cycle(self.baseline, SETTINGS)
        self.assertEqual(first, second)
        self.assertEqual(len(first["cases"]), 2)
        self.assertEqual(first["model"]["candidate_is_independently_scored"], True)
        self.assertGreater(first["metrics"]["total_cost"], 0)
        self.assertGreater(first["metrics"]["served_teu"], 0)
        self.assertGreaterEqual(
            first["metrics"]["reliability_adjusted_cost"], first["metrics"]["total_cost"]
        )
        self.assertLessEqual(
            first["metrics"]["reliability_adjusted_profit"], first["metrics"]["profit"]
        )

    def test_candidate_controls_metrics_but_does_not_change_scenario(self):
        slow = evaluate_service_cycle({**self.baseline, "speed_knots": 13.0}, SETTINGS)
        fast = evaluate_service_cycle({**self.baseline, "speed_knots": 22.0}, SETTINGS)
        self.assertNotEqual(slow["metrics"]["total_cost"], fast["metrics"]["total_cost"])
        self.assertGreater(fast["metrics"]["fuel_consumption_tons"], slow["metrics"]["fuel_consumption_tons"])
        self.assertEqual(slow["cases"][1]["scenario"], fast["cases"][1]["scenario"])

    def test_invalid_candidate_is_rejected_by_environment_too(self):
        with self.assertRaises(ValueError):
            evaluate_service_cycle({**self.baseline, "speed_knots": 30.0}, SETTINGS)

    def test_optpilot_entrypoint_writes_declared_artifacts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            result = evaluate(self.baseline, {"workspace": temp_dir, "settings": SETTINGS})
            self.assertEqual(result["status"], "success")
            self.assertIn("total_cost", result["metric_values"])
            paths = [Path(item["path"]) for item in result["output_files"]]
            self.assertTrue(all(path.is_file() for path in paths))
            payload = json.loads((Path(temp_dir) / "liner_service_cycle_metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["metrics"], result["metric_values"])


if __name__ == "__main__":
    unittest.main()
