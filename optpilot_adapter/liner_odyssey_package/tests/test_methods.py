from __future__ import annotations

import importlib.util
import random
import unittest
from pathlib import Path
from types import SimpleNamespace


PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def load_class(path: Path, class_name: str):
    spec = importlib.util.spec_from_file_location(class_name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, class_name)


AdaptiveMethod = load_class(
    PACKAGE_ROOT / "methods" / "adaptive_parameter_search" / "method.py",
    "AdaptiveLinerParameterSearchMethod",
)
FixedMethod = load_class(
    PACKAGE_ROOT / "methods" / "fixed_baseline" / "method.py",
    "FixedLinerBaselineMethod",
)


SCHEMA = {
    "speed_knots": {"min": 12.0, "max": 24.0, "default": 18.0},
    "schedule_buffer_hours": {"min": 0.0, "max": 72.0, "default": 24.0},
    "capacity_commitment_ratio": {"min": 0.5, "max": 0.98, "default": 0.82},
    "recovery_speed_increment_knots": {"min": 0.0, "max": 3.0, "default": 1.0},
}


def study_spec(direction: str = "minimize"):
    return SimpleNamespace(
        candidate={
            "context": {"candidate": {"parameters": {"schema": SCHEMA}}}
        },
        objective={"primaryMetric": {"name": "total_cost", "direction": direction}},
    )


class MethodTests(unittest.TestCase):
    def test_fixed_method_emits_exactly_one_candidate(self):
        definition = {
            "id": "fixed",
            "config": {
                "values": {
                    "speed_knots": 18.0,
                    "schedule_buffer_hours": 24.0,
                    "capacity_commitment_ratio": 0.82,
                    "recovery_speed_increment_knots": 1.0,
                }
            },
        }
        method = FixedMethod(definition, study_spec(), random.Random(1))
        self.assertEqual(len(method.propose(1, {})), 1)
        self.assertEqual(method.propose(1, {}), [])

    def test_adaptive_method_is_bounded_unique_and_evidence_aware(self):
        definition = {
            "id": "adaptive",
            "config": {
                "searchSpace": SCHEMA,
                "anchors": [
                    {
                        "speed_knots": 18.0,
                        "schedule_buffer_hours": 24.0,
                        "capacity_commitment_ratio": 0.82,
                        "recovery_speed_increment_knots": 1.0,
                    }
                ],
            },
        }
        method = AdaptiveMethod(definition, study_spec(), random.Random(7))
        first = method.propose(2, {})
        self.assertEqual(len(first), 2)
        for candidate in first:
            for name, value in candidate["spec"].items():
                self.assertGreaterEqual(value, SCHEMA[name]["min"])
                self.assertLessEqual(value, SCHEMA[name]["max"])
        method.observe(
            [
                {
                    "candidate_id": first[1]["candidate_id"],
                    "metric_values": {"total_cost": 100.0},
                },
                {
                    "candidate_id": first[0]["candidate_id"],
                    "metric_values": {"total_cost": 200.0},
                },
            ]
        )
        self.assertEqual(method._best_spec, first[1]["spec"])
        second = method.propose(3, {})
        self.assertEqual(len(second), 3)
        self.assertTrue(all(item["generator"]["strategy"] == "best_neighborhood" for item in second))
        all_specs = [tuple(sorted(item["spec"].items())) for item in first + second]
        self.assertEqual(len(all_specs), len(set(all_specs)))


if __name__ == "__main__":
    unittest.main()

