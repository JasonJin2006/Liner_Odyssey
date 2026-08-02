"""Independent validator and scorer for a full route leg-speed plan."""

from __future__ import annotations

from math import isfinite
from typing import Any, Mapping, Sequence

from liner_odyssey.data.routes import load_default_routes_dict
from liner_odyssey.data.vessels import load_default_vessels_dict


JsonDict = dict[str, Any]


def evaluate_leg_speed_plan(candidate: Mapping[str, Any], case: Mapping[str, Any]) -> JsonDict:
    route = load_default_routes_dict().get(str(case.get("route_id", "AE1")))
    vessel = load_default_vessels_dict().get(str(case.get("vessel_imo", "9839430")))
    if route is None or vessel is None:
        raise ValueError("Speed-plan case refers to an unknown route or vessel.")
    raw_speeds = candidate.get("leg_speeds")
    if not isinstance(raw_speeds, Sequence) or isinstance(raw_speeds, (str, bytes)):
        raise TypeError("Candidate leg_speeds must be an array.")
    if len(raw_speeds) != len(route.legs):
        raise ValueError(
            f"Candidate must provide {len(route.legs)} leg speeds for route {route.id}; "
            f"received {len(raw_speeds)}."
        )
    speeds = [_validated_speed(value, vessel, index) for index, value in enumerate(raw_speeds)]

    leg_results = []
    total_hours = 0.0
    total_fuel = 0.0
    for index, (leg, speed) in enumerate(zip(route.legs, speeds)):
        hours = leg.actual_transit_time(speed)
        sailing_hours = leg.distance_nm / speed
        fuel_tons = (
            vessel.fuel_consumption_at_speed(speed, warn_on_excess=False) * sailing_hours / 24.0
        )
        total_hours += hours
        total_fuel += fuel_tons
        leg_results.append(
            {
                "leg_index": index,
                "origin": leg.origin_port,
                "destination": leg.destination_port,
                "distance_nm": leg.distance_nm,
                "speed_knots": speed,
                "transit_hours": round(hours, 6),
                "fuel_tons": round(fuel_tons, 6),
            }
        )

    available_hours = float(case.get("total_available_hours", 770.0))
    late_hours = max(total_hours - available_hours, 0.0)
    fuel_cost = total_fuel * float(case.get("fuel_price_per_ton", 600.0))
    co2_emissions = total_fuel * float(case.get("co2_tons_per_ton_fuel", 3.114))
    carbon_cost = co2_emissions * float(case.get("carbon_price_per_ton", 90.0))
    time_cost = total_hours * float(case.get("time_value_per_hour", 2500.0))
    delay_penalty = late_hours * float(case.get("delay_penalty_per_hour", 12000.0))
    total_cost = fuel_cost + carbon_cost + time_cost + delay_penalty
    metrics = {
        "total_cost": round(total_cost, 6),
        "fuel_cost": round(fuel_cost, 6),
        "carbon_cost": round(carbon_cost, 6),
        "time_cost": round(time_cost, 6),
        "delay_penalty": round(delay_penalty, 6),
        "fuel_consumption_tons": round(total_fuel, 6),
        "co2_emissions": round(co2_emissions, 6),
        "total_transit_hours": round(total_hours, 6),
        "late_hours": round(late_hours, 6),
        "average_speed_knots": round(sum(speeds) / len(speeds), 6),
        "feasible": 1.0 if late_hours <= 1e-9 else 0.0,
    }
    return {
        "case_id": str(case.get("id", "leg-speed-plan")),
        "scope": {"route_id": route.id, "vessel_imo": vessel.imo, "leg_count": len(route.legs)},
        "candidate": {"leg_speeds": speeds},
        "metrics": metrics,
        "constraint_results": {
            "all_speeds_within_vessel_limits": True,
            "meets_total_available_hours": late_hours <= 1e-9,
            "available_hours": available_hours,
        },
        "legs": leg_results,
        "candidate_is_independently_scored": True,
    }


def _validated_speed(raw: Any, vessel: Any, index: int) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise TypeError(f"leg_speeds[{index}] must be numeric.")
    speed = float(raw)
    if not isfinite(speed):
        raise ValueError(f"leg_speeds[{index}] must be finite.")
    if not vessel.min_speed_knots <= speed <= vessel.max_speed_knots:
        raise ValueError(
            f"leg_speeds[{index}]={speed} is outside vessel limits "
            f"[{vessel.min_speed_knots}, {vessel.max_speed_knots}]."
        )
    return speed

