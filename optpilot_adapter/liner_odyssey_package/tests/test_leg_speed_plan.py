from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = PACKAGE_ROOT.parents[1]
MODEL_ROOT = PACKAGE_ROOT / "environments" / "leg_speed_plan"
sys.path.insert(0, str(PROJECT_ROOT / "backend"))
sys.path.insert(0, str(MODEL_ROOT))

from speed_model import evaluate_leg_speed_plan  # noqa: E402


CASE = json.loads((MODEL_ROOT / "case_ae1.json").read_text(encoding="utf-8"))


class LegSpeedPlanTests(unittest.TestCase):
    def test_uniform_plan_is_independently_scored(self):
        result = evaluate_leg_speed_plan({"leg_speeds": [18.0] * 7}, CASE)
        self.assertTrue(result["candidate_is_independently_scored"])
        self.assertEqual(result["scope"]["leg_count"], 7)
        self.assertGreater(result["metrics"]["total_cost"], 0)
        self.assertEqual(len(result["legs"]), 7)

    def test_wrong_shape_and_out_of_bounds_speeds_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_leg_speed_plan({"leg_speeds": [18.0]}, CASE)
        with self.assertRaises(ValueError):
            evaluate_leg_speed_plan({"leg_speeds": [30.0] * 7}, CASE)


if __name__ == "__main__":
    unittest.main()

