"""Small deterministic scenario-grid method for Liner Odyssey."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List


class LinerScenarioGridMethod:
    def __init__(self, definition: Dict[str, Any], study_spec, rng=None):
        self.definition = definition
        self.study_spec = study_spec
        self.rng = rng
        self._cursor = 0

    def propose(self, n_candidates: int, study_state: Dict[str, Any]) -> List[Dict[str, Any]]:
        if n_candidates <= 0:
            return []
        settings = dict(self.definition.get("config") or {})
        candidates = list(settings.get("candidates") or _default_candidates())
        batch = []
        while self._cursor < len(candidates) and len(batch) < n_candidates:
            spec = dict(candidates[self._cursor])
            self._cursor += 1
            batch.append(
                {
                    "candidate_id": f"liner-scenario-{self._cursor}-{uuid.uuid4().hex[:8]}",
                    "format": "parameters",
                    "spec": spec,
                    "generator": {
                        "method_id": self.definition["id"],
                        "strategy": "scenario_grid",
                    },
                }
            )
        return batch

    def observe(self, observations: List[Dict[str, Any]]) -> None:
        return None


def _default_candidates() -> List[Dict[str, Any]]:
    return [
        {
            "problem": "speed_optimization",
            "predictor": "fuel_consumption",
            "fuel_price_per_ton": 600.0,
            "carbon_price": 90.0,
            "demand_growth_pct": 4.2,
            "congestion_multiplier": 1.0,
            "reliability_target": 0.9,
        }
    ]

