"""Emit one auditable baseline operating decision."""

from __future__ import annotations

from typing import Any


JsonDict = dict[str, Any]


class FixedLinerBaselineMethod:
    def __init__(self, definition: JsonDict, study_spec: Any, rng: Any = None):
        self.definition = definition
        self.study_spec = study_spec
        self._emitted = False

    def propose(self, n_candidates: int, study_state: JsonDict) -> list[JsonDict]:
        if self._emitted or n_candidates <= 0:
            return []
        self._emitted = True
        values = dict(self.definition.get("config", {}).get("values", {}))
        return [
            {
                "candidate_id": "liner-fixed-baseline-0001",
                "format": "parameters",
                "spec": values,
                "generator": {
                    "method_id": self.definition["id"],
                    "strategy": "fixed_liner_baseline",
                },
            }
        ]

    def observe(self, observations: list[JsonDict]) -> None:
        return None

