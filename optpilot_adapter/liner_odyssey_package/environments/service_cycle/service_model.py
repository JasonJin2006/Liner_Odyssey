"""Independent service-cycle scoring built on Liner Odyssey domain data.

This module is environment-owned. It never calls a Liner Odyssey optimizer and
never trusts an objective reported by a method. A method only supplies the four
controllable values in ``candidate``; this module validates and scores them.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from math import isfinite
from typing import Any, Mapping, Sequence

from liner_odyssey.data.routes import load_default_routes_dict
from liner_odyssey.data.vessels import load_default_vessels_dict


JsonDict = dict[str, Any]


@dataclass(frozen=True)
class OperatingDecision:
    speed_knots: float
    schedule_buffer_hours: float
    capacity_commitment_ratio: float
    recovery_speed_increment_knots: float


@dataclass(frozen=True)
class ScenarioCase:
    case_id: str
    weight: float = 1.0
    congestion_multiplier: float = 1.0
    demand_growth_pct: float = 0.0
    disruption_type: str = "none"
    disruption_severity: float = 0.0


DISRUPTION_HOURS = {
    "none": 0.0,
    "port_congestion": 72.0,
    "canal_closure": 132.0,
    "severe_weather": 60.0,
}


def evaluate_service_cycle(candidate: Mapping[str, Any], settings: Mapping[str, Any]) -> JsonDict:
    """Evaluate one decision over all environment-owned scenario cases."""
    decision = _parse_decision(candidate)
    route, vessel = _load_scope(settings)
    _validate_decision(decision, vessel)
    cases = _parse_cases(settings.get("cases"))
    case_results = [
        _evaluate_case(decision, scenario, route=route, vessel=vessel, settings=settings)
        for scenario in cases
    ]
    metrics = _aggregate_case_metrics(case_results, cases)
    reliability_target = float(settings.get("reliability_target", 0.90)) * 100.0
    constraint_results = {
        "speed_within_vessel_limits": True,
        "all_cases_meet_reliability_target": all(
            result["metrics"]["on_time_rate"] >= reliability_target for result in case_results
        ),
        "reliability_target_pct": reliability_target,
        "per_case": {
            result["case_id"]: {
                "meets_reliability_target": result["metrics"]["on_time_rate"]
                >= reliability_target,
                "on_time_rate": result["metrics"]["on_time_rate"],
            }
            for result in case_results
        },
    }
    return {
        "decision": asdict(decision),
        "scope": {
            "route_id": route.id,
            "route_name": route.name,
            "vessel_imo": vessel.imo,
            "vessel_name": vessel.name,
            "distance_nm": route.total_distance_nm(),
            "port_calls": len(route.rotation),
        },
        "metrics": metrics,
        "constraint_results": constraint_results,
        "cases": case_results,
        "model": {
            "id": "liner-service-cycle-v1",
            "source": "liner_odyssey domain route and vessel models",
            "candidate_is_independently_scored": True,
        },
    }


def _parse_decision(candidate: Mapping[str, Any]) -> OperatingDecision:
    required = (
        "speed_knots",
        "schedule_buffer_hours",
        "capacity_commitment_ratio",
        "recovery_speed_increment_knots",
    )
    missing = [name for name in required if name not in candidate]
    if missing:
        raise ValueError(f"Candidate is missing required decision values: {missing}")
    values: JsonDict = {}
    for name in required:
        raw = candidate[name]
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise TypeError(f"Candidate value {name!r} must be numeric.")
        value = float(raw)
        if not isfinite(value):
            raise ValueError(f"Candidate value {name!r} must be finite.")
        values[name] = value
    return OperatingDecision(**values)


def _load_scope(settings: Mapping[str, Any]):
    route_id = str(settings.get("route_id", "AE1"))
    vessel_imo = str(settings.get("vessel_imo", "9839430"))
    route = load_default_routes_dict().get(route_id)
    vessel = load_default_vessels_dict().get(vessel_imo)
    if route is None:
        raise ValueError(f"Unknown Liner Odyssey route_id: {route_id}")
    if vessel is None:
        raise ValueError(f"Unknown Liner Odyssey vessel_imo: {vessel_imo}")
    if not route.legs:
        raise ValueError(f"Route {route_id} has no evaluable legs.")
    return route, vessel


def _validate_decision(decision: OperatingDecision, vessel: Any) -> None:
    if not vessel.min_speed_knots <= decision.speed_knots <= vessel.max_speed_knots:
        raise ValueError(
            f"speed_knots must be within vessel limits "
            f"[{vessel.min_speed_knots}, {vessel.max_speed_knots}]."
        )
    if not 0.0 <= decision.schedule_buffer_hours <= 120.0:
        raise ValueError("schedule_buffer_hours must be in [0, 120].")
    if not 0.50 <= decision.capacity_commitment_ratio <= 0.98:
        raise ValueError("capacity_commitment_ratio must be in [0.50, 0.98].")
    if not 0.0 <= decision.recovery_speed_increment_knots <= 3.0:
        raise ValueError("recovery_speed_increment_knots must be in [0, 3].")


def _parse_cases(raw_cases: Any) -> list[ScenarioCase]:
    if not isinstance(raw_cases, Sequence) or isinstance(raw_cases, (str, bytes)) or not raw_cases:
        raise ValueError("Environment evaluator settings.cases must be a non-empty list.")
    cases: list[ScenarioCase] = []
    for index, raw_case in enumerate(raw_cases):
        if not isinstance(raw_case, Mapping):
            raise TypeError(f"settings.cases[{index}] must be an object.")
        disruption_type = str(raw_case.get("disruption_type", "none"))
        if disruption_type not in DISRUPTION_HOURS:
            raise ValueError(f"Unsupported disruption_type: {disruption_type}")
        case = ScenarioCase(
            case_id=str(raw_case.get("id") or f"case-{index + 1}"),
            weight=float(raw_case.get("weight", 1.0)),
            congestion_multiplier=float(raw_case.get("congestion_multiplier", 1.0)),
            demand_growth_pct=float(raw_case.get("demand_growth_pct", 0.0)),
            disruption_type=disruption_type,
            disruption_severity=float(raw_case.get("disruption_severity", 0.0)),
        )
        if case.weight <= 0:
            raise ValueError(f"Case {case.case_id!r} weight must be positive.")
        if not 0.5 <= case.congestion_multiplier <= 3.0:
            raise ValueError(f"Case {case.case_id!r} congestion_multiplier must be in [0.5, 3].")
        if not 0.0 <= case.disruption_severity <= 1.0:
            raise ValueError(f"Case {case.case_id!r} disruption_severity must be in [0, 1].")
        cases.append(case)
    return cases


def _evaluate_case(
    decision: OperatingDecision,
    scenario: ScenarioCase,
    *,
    route: Any,
    vessel: Any,
    settings: Mapping[str, Any],
) -> JsonDict:
    distance_nm = max(float(route.total_distance_nm()), 1.0)
    port_calls = max(len(route.rotation), 2)
    weather_speed_loss = (
        1.5 * scenario.disruption_severity
        if scenario.disruption_type == "severe_weather"
        else 0.0
    )
    recovery_increment = decision.recovery_speed_increment_knots * scenario.disruption_severity
    effective_speed = min(
        max(decision.speed_knots - weather_speed_loss + recovery_increment, vessel.min_speed_knots),
        vessel.max_speed_knots,
    )

    sailing_hours = distance_nm / effective_speed
    port_stay_hours = float(settings.get("port_stay_hours_per_call", 14.4))
    port_hours = port_calls * port_stay_hours * scenario.congestion_multiplier
    disruption_hours = DISRUPTION_HOURS[scenario.disruption_type] * scenario.disruption_severity
    congestion_delay_hours = max(scenario.congestion_multiplier - 1.0, 0.0) * port_calls * 6.0
    physical_delay_hours = disruption_hours + congestion_delay_hours
    residual_delay_hours = max(physical_delay_hours - decision.schedule_buffer_hours, 0.0)
    transit_hours = sailing_hours + port_hours + disruption_hours
    transit_days = transit_hours / 24.0

    sailing_fuel = vessel.fuel_consumption_at_speed(
        effective_speed, warn_on_excess=False
    ) * sailing_hours / 24.0
    port_fuel = vessel.fuel_consumption_at_berth * port_hours / 24.0
    fuel_tons = sailing_fuel + port_fuel
    co2_emissions = fuel_tons * float(settings.get("co2_tons_per_ton_fuel", 3.114))

    demand_ratio = min(max(0.78 * (1.0 + scenario.demand_growth_pct / 100.0), 0.45), 0.98)
    served_ratio = min(decision.capacity_commitment_ratio, demand_ratio)
    served_teu = vessel.capacity_teu * served_ratio
    revenue = served_teu * float(settings.get("freight_rate_per_teu", 1325.0))

    charter_daily = float(
        vessel.charter_rate_per_day
        or settings.get("fallback_charter_rate_per_teu_day", 3.0) * vessel.capacity_teu
    )
    operating_cost = charter_daily * transit_days
    fuel_cost = fuel_tons * float(settings.get("fuel_price_per_ton", 600.0))
    carbon_cost = co2_emissions * float(settings.get("carbon_price_per_ton", 90.0))
    port_cost = port_calls * float(settings.get("port_call_cost", 35000.0))
    buffer_reserve_cost = (
        decision.schedule_buffer_hours / 24.0
        * charter_daily
        * float(settings.get("buffer_reserve_cost_factor", 0.35))
    )
    delay_penalty = residual_delay_hours * float(settings.get("delay_penalty_per_hour", 5000.0))
    handling_cost = served_teu * float(settings.get("handling_cost_per_teu", 65.0))
    total_cost = (
        operating_cost
        + fuel_cost
        + carbon_cost
        + port_cost
        + buffer_reserve_cost
        + delay_penalty
        + handling_cost
    )
    profit = revenue - total_cost
    on_time_rate = min(max(0.985 - residual_delay_hours / 240.0, 0.35), 0.999) * 100.0
    reliability_target = float(settings.get("reliability_target", 0.90)) * 100.0
    reliability_shortfall_pct = max(reliability_target - on_time_rate, 0.0)
    reliability_penalty = reliability_shortfall_pct * float(
        settings.get("reliability_shortfall_penalty_per_pct", 500000.0)
    )

    metrics = {
        "total_cost": round(total_cost, 4),
        "profit": round(profit, 4),
        "reliability_adjusted_cost": round(total_cost + reliability_penalty, 4),
        "reliability_adjusted_profit": round(profit - reliability_penalty, 4),
        "reliability_shortfall_pct": round(reliability_shortfall_pct, 4),
        "co2_emissions": round(co2_emissions, 4),
        "on_time_rate": round(on_time_rate, 4),
        "transit_days": round(transit_days, 4),
        "served_teu": round(served_teu, 4),
        "fuel_consumption_tons": round(fuel_tons, 4),
        "operating_speed_knots": round(effective_speed, 4),
        "residual_delay_hours": round(residual_delay_hours, 4),
        "feasible": 1.0 if on_time_rate >= reliability_target else 0.0,
    }
    return {
        "case_id": scenario.case_id,
        "scenario": asdict(scenario),
        "metrics": metrics,
        "cost_breakdown": {
            "operating_cost": round(operating_cost, 4),
            "fuel_cost": round(fuel_cost, 4),
            "carbon_cost": round(carbon_cost, 4),
            "port_cost": round(port_cost, 4),
            "buffer_reserve_cost": round(buffer_reserve_cost, 4),
            "delay_penalty": round(delay_penalty, 4),
            "handling_cost": round(handling_cost, 4),
            "reliability_penalty": round(reliability_penalty, 4),
        },
    }


def _aggregate_case_metrics(case_results: Sequence[JsonDict], cases: Sequence[ScenarioCase]) -> JsonDict:
    total_weight = sum(case.weight for case in cases)
    names = tuple(case_results[0]["metrics"].keys())
    return {
        name: round(
            sum(result["metrics"][name] * case.weight for result, case in zip(case_results, cases))
            / total_weight,
            4,
        )
        for name in names
    }
