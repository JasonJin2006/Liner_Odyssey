"""Candidate producers for the independent leg-speed-plan environment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from liner_odyssey.data.routes import load_default_routes_dict
from liner_odyssey.data.vessels import load_default_vessels_dict
from liner_odyssey.optimization.base import ProblemConfig
from liner_odyssey.optimization.problems.speed_optimization import (
    LegInfo,
    ScheduleConstraint,
    SpeedOptimizationProblem,
)


JsonDict = dict[str, Any]


class LinerAnalyticSpeedMethod:
    """Use the original Liner optimizer only to produce a candidate solution."""

    def __init__(self, definition: JsonDict, study_spec: Any, rng: Any = None):
        self.definition = definition
        self.study_spec = study_spec
        self._emitted = False

    def propose(self, n_candidates: int, study_state: JsonDict) -> list[JsonDict]:
        if self._emitted or n_candidates <= 0:
            return []
        case = _load_speed_case(study_state)
        route = load_default_routes_dict()[str(case["route_id"])]
        vessel = load_default_vessels_dict()[str(case["vessel_imo"])]
        legs = [
            LegInfo(
                origin=leg.origin_port,
                destination=leg.destination_port,
                distance_nm=leg.distance_nm,
                min_speed=vessel.min_speed_knots,
                max_speed=vessel.max_speed_knots,
                design_speed=vessel.design_speed_knots,
                canal_transit_hours=leg.canal_transit_hours,
            )
            for leg in route.legs
        ]
        problem = SpeedOptimizationProblem(
            ProblemConfig(
                name="optpilot-leg-speed-method",
                parameters={
                    "solver": "analytic",
                    "fuel_price_per_ton": float(case["fuel_price_per_ton"]),
                    "carbon_tax_per_ton": float(case["carbon_price_per_ton"]),
                    "time_value_factor": float(case["time_value_per_hour"]),
                },
            )
        )
        problem.configure(
            legs,
            ScheduleConstraint(
                total_available_hours=float(case["total_available_hours"]),
                delay_penalty_per_hour=float(case["delay_penalty_per_hour"]),
            ),
        )
        result = problem.solve()
        if not result.success:
            raise RuntimeError(f"Liner speed solver failed to produce a candidate: {result.message}")
        self._emitted = True
        return [
            {
                "candidate_id": "liner-analytic-speed-0001",
                "format": "parameters",
                "spec": {"leg_speeds": list(result.decision_variables["leg_speeds"])},
                "generator": {
                    "method_id": self.definition["id"],
                    "strategy": "liner_odyssey_analytic_speed_solver",
                    "solver_status": result.solver_status,
                    "method_reported_objective_ignored_by_environment": True,
                },
            }
        ]

    def observe(self, observations: list[JsonDict]) -> None:
        return None


class UniformSpeedBaselineMethod:
    def __init__(self, definition: JsonDict, study_spec: Any, rng: Any = None):
        self.definition = definition
        self._emitted = False

    def propose(self, n_candidates: int, study_state: JsonDict) -> list[JsonDict]:
        if self._emitted or n_candidates <= 0:
            return []
        case = _load_speed_case(study_state)
        route = load_default_routes_dict()[str(case["route_id"])]
        speed = float(self.definition.get("config", {}).get("speedKnots", 18.0))
        self._emitted = True
        return [
            {
                "candidate_id": "liner-uniform-speed-0001",
                "format": "parameters",
                "spec": {"leg_speeds": [speed] * len(route.legs)},
                "generator": {
                    "method_id": self.definition["id"],
                    "strategy": "uniform_speed_baseline",
                },
            }
        ]

    def observe(self, observations: list[JsonDict]) -> None:
        return None


def _load_speed_case(study_state: JsonDict) -> JsonDict:
    candidate_context = study_state.get("candidate_context", {})
    method_context = candidate_context.get("methodContext", {})
    for reference in method_context.get("references", []):
        if reference.get("type") == "liner_speed_case":
            return json.loads(Path(str(reference["path"])).read_text(encoding="utf-8"))
    raise ValueError("Speed method requires a liner_speed_case methodContext reference.")

