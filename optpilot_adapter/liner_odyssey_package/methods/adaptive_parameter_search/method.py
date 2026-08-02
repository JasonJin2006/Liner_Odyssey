"""Reproducible, evidence-aware search over the environment parameter schema."""

from __future__ import annotations

from typing import Any, Mapping


JsonDict = dict[str, Any]


class AdaptiveLinerParameterSearchMethod:
    """Start from domain anchors, then perturb the best observed decision."""

    def __init__(self, definition: JsonDict, study_spec: Any, rng: Any = None):
        self.definition = definition
        self.study_spec = study_spec
        self.settings = dict(definition.get("config", {}))
        self.rng = rng
        self.schema = self._search_space()
        self._counter = 0
        self._anchors = list(self.settings.get("anchors", []))
        self._seen: set[tuple[tuple[str, float], ...]] = set()
        self._submitted: dict[str, JsonDict] = {}
        self._best_spec: JsonDict | None = None
        self._best_metric: float | None = None

    def propose(self, n_candidates: int, study_state: JsonDict) -> list[JsonDict]:
        candidates: list[JsonDict] = []
        attempts = 0
        while len(candidates) < max(n_candidates, 0) and attempts < max(n_candidates, 1) * 50:
            attempts += 1
            if self._anchors:
                raw_spec = dict(self._anchors.pop(0))
                strategy = "domain_anchor"
            elif self._best_spec is not None:
                raw_spec = self._perturb_best()
                strategy = "best_neighborhood"
            else:
                raw_spec = self._random_spec()
                strategy = "schema_random"
            spec = self._bounded_spec(raw_spec)
            key = tuple(sorted(spec.items()))
            if key in self._seen:
                continue
            self._seen.add(key)
            self._counter += 1
            candidate_id = f"liner-adaptive-{self._counter:04d}"
            self._submitted[candidate_id] = spec
            candidates.append(
                {
                    "candidate_id": candidate_id,
                    "format": "parameters",
                    "spec": spec,
                    "generator": {
                        "method_id": self.definition["id"],
                        "strategy": strategy,
                        "candidate_index": self._counter,
                    },
                }
            )
        return candidates

    def observe(self, observations: list[JsonDict]) -> None:
        metric_name, direction = self._objective()
        for observation in observations:
            candidate_id = str(observation.get("candidate_id", ""))
            metric_values = observation.get("metric_values", {})
            if candidate_id not in self._submitted or metric_name not in metric_values:
                continue
            value = float(metric_values[metric_name])
            if self._best_metric is None or self._is_better(value, self._best_metric, direction):
                self._best_metric = value
                self._best_spec = dict(self._submitted[candidate_id])

    def _search_space(self) -> JsonDict:
        configured = self.settings.get("searchSpace", {})
        if isinstance(configured, Mapping) and configured:
            return dict(configured)
        candidate = getattr(self.study_spec, "candidate", {}) or {}
        return dict(
            candidate.get("context", {})
            .get("candidate", {})
            .get("parameters", {})
            .get("schema", {})
        )

    def _objective(self) -> tuple[str, str]:
        objective = getattr(self.study_spec, "objective", {}) or {}
        primary = objective.get("primaryMetric", {})
        return str(primary.get("name", "total_cost")), str(primary.get("direction", "minimize"))

    @staticmethod
    def _is_better(value: float, incumbent: float, direction: str) -> bool:
        return value > incumbent if direction == "maximize" else value < incumbent

    def _random_spec(self) -> JsonDict:
        return {
            name: self.rng.uniform(float(item["min"]), float(item["max"]))
            for name, item in self.schema.items()
        }

    def _perturb_best(self) -> JsonDict:
        assert self._best_spec is not None
        scale = float(self.settings.get("neighborhoodScale", 0.18))
        return {
            name: float(self._best_spec[name])
            + self.rng.uniform(-1.0, 1.0)
            * (float(item["max"]) - float(item["min"]))
            * scale
            for name, item in self.schema.items()
        }

    def _bounded_spec(self, raw: Mapping[str, Any]) -> JsonDict:
        result: JsonDict = {}
        for name, item in self.schema.items():
            low = float(item["min"])
            high = float(item["max"])
            value = float(raw.get(name, item.get("default", (low + high) / 2.0)))
            result[name] = round(min(max(value, low), high), 6)
        return result

