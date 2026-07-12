"""World-model adapters for optimization and ML analysis APIs."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, timedelta
from enum import Enum
from time import perf_counter
from typing import Any

from ..data.loader import DataLoader
from ..optimization.base import ProblemConfig, ProblemResult
from ..ml.base import PredictionResult, PredictorConfig


DEFAULT_SCENARIO = {
    "fuel_price_per_ton": 600.0,
    "carbon_price": 90.0,
    "demand_growth_pct": 4.2,
    "congestion_multiplier": 1.0,
    "reliability_target": 0.9,
}


def _jsonify(value: Any) -> Any:
    if is_dataclass(value):
        return _jsonify(asdict(value))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(k): _jsonify(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonify(v) for v in value]
    return value


def _first_route(loader: DataLoader):
    return next((r for r in loader.routes.values() if r.legs and len(r.rotation) >= 2), None)


def _first_vessel(loader: DataLoader):
    return next(iter(loader.vessels.values()), None)


def _route_ports(loader: DataLoader, route=None):
    route = route or _first_route(loader)
    if route is None:
        return []
    return [loader.ports[c] for c in route.rotation if c in loader.ports]


def world_snapshot(loader: DataLoader) -> dict[str, Any]:
    route = _first_route(loader)
    vessel = _first_vessel(loader)
    regions = sorted({p.region.value for p in loader.ports.values()})
    ais_ready = bool(loader.ais_overlay and loader.ais_overlay.ready and loader.ais_overlay.matched > 0)
    return {
        "data_mode": "sample_with_wpi_ports_and_ais_file" if ais_ready else "sample_with_wpi_ports",
        "data_freshness": "static_code_seed",
        "source_note": "港口坐标使用 WPI 公开源匹配缓存；船位可由本地 AIS CSV 覆盖；航线、泊位经济参数和吞吐假设仍是样例/估算。",
        "data_sources": [
            "NGA World Port Index coordinate cache",
            "data/raw/ais_sample.csv" if ais_ready else "built-in sample vessel positions",
            "backend/liner_odyssey/data/ports.py",
            "backend/liner_odyssey/data/vessels.py",
            "backend/liner_odyssey/data/routes.py",
            "backend/liner_odyssey/data/trade_lanes.py",
            "backend/liner_odyssey/data/ports_data/*.py",
        ],
        "scenario_defaults": DEFAULT_SCENARIO,
        "analysis_truth_level": {
            "optimization": "真实求解函数 + 小规模样例输入",
            "ml": "统计/规则/物理公式预测 + 合成历史样本",
            "production_ready": False,
        },
        "truth_mix": {
            "port_coordinates": "NGA WPI matched records + terminal display-coordinate overrides",
            "vessel_positions": "local AIS CSV overlay" if ais_ready else "built-in sample positions",
            "routes": "built-in sample route rotations and waypoints",
            "berth_economics": "built-in sample or estimated parameters",
        },
        "ais_overlay": {
            "ready": loader.ais_overlay.ready if loader.ais_overlay else False,
            "matched": loader.ais_overlay.matched if loader.ais_overlay else 0,
            "records": loader.ais_overlay.records if loader.ais_overlay else 0,
            "latest_timestamp": loader.ais_overlay.latest_timestamp if loader.ais_overlay else None,
        },
        "ports": len(loader.ports),
        "routes": len(loader.routes),
        "vessels": len(loader.vessels),
        "regions": regions,
        "primary_route": {
            "id": route.id,
            "name": route.name,
            "rotation": route.rotation,
            "legs": len(route.legs),
            "distance_nm": round(route.total_distance_nm(), 1),
        } if route else None,
        "primary_vessel": {
            "imo": vessel.imo,
            "name": vessel.name,
            "type": vessel.vessel_type.value,
            "capacity_teu": vessel.capacity_teu,
            "design_speed_knots": vessel.design_speed_knots,
        } if vessel else None,
        "coverage": {
            "optimization_problems": [
                "network_design",
                "vessel_deployment",
                "speed",
                "bunkering",
                "cargo_routing",
                "slot_allocation",
                "empty_container",
                "port_calling",
                "schedule_buffer",
                "emission_control",
            ],
            "ml_predictors": [
                "demand",
                "delay",
                "eta",
                "speed_recommendation",
                "anomaly",
                "fuel",
                "container_flow",
            ],
        },
    }


def scenario_from_overrides(overrides: dict[str, Any] | None = None) -> dict[str, float]:
    scenario = DEFAULT_SCENARIO.copy()
    for key in scenario:
        if overrides and key in overrides:
            try:
                scenario[key] = float(overrides[key])
            except (TypeError, ValueError):
                pass
    scenario["demand_multiplier"] = 1 + scenario["demand_growth_pct"] / 100
    return scenario


def analysis_lineage(kind: str, scenario: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
    return {
        "data_mode": "built_in_sample",
        "source": "DataLoader.load_default()",
        "scenario": scenario,
        "scope": scope,
        "disclaimer": (
            "当前结果由内置样例世界模型和可调场景参数计算得到；"
            "适合验证交互与算法链路，不代表真实生产业务数据。"
        ),
        "model_class": "optimization_solver" if kind == "optimization" else "lightweight_predictor",
    }


def _world_legs(loader: DataLoader, limit: int = 8) -> list[dict[str, Any]]:
    legs = []
    for route in loader.routes.values():
        for leg in route.legs:
            if leg.origin_port in loader.ports and leg.destination_port in loader.ports:
                legs.append({"route": route, "leg": leg})
                if len(legs) >= limit:
                    return legs
    return legs


def _vessel_type_options(loader: DataLoader):
    from ..optimization.problems.vessel_deployment import VesselAllocationOption

    grouped: dict[str, list] = {}
    for vessel in loader.vessels.values():
        grouped.setdefault(vessel.vessel_type.value, []).append(vessel)

    options = []
    for type_name, vessels in grouped.items():
        sample = vessels[0]
        options.append(
            VesselAllocationOption(
                type_name=type_name,
                capacity_teu=sample.capacity_teu,
                design_speed_knots=sample.design_speed_knots,
                fuel_cons_day=sample.fuel_consumption_at_design,
                op_cost_per_day=max(sample.charter_rate_per_day or 0, sample.capacity_teu * 2.5),
                charter_in_cost_per_day=max(sample.charter_rate_per_day or 0, sample.capacity_teu * 3.2),
                available_owned=len(vessels),
                max_charter_in=3,
                max_speed_knots=sample.max_speed_knots,
                min_speed_knots=sample.min_speed_knots,
            )
        )
    return options


def configure_problem_from_world(name: str, loader: DataLoader, overrides: dict[str, Any] | None = None):
    overrides = overrides or {}
    scenario = scenario_from_overrides(overrides)

    if name == "speed_optimization":
        from ..optimization.problems.speed_optimization import (
            LegInfo,
            ScheduleConstraint,
            SpeedOptimizationProblem,
        )

        route = _first_route(loader)
        vessel = _first_vessel(loader)
        legs = [
            LegInfo(
                origin=l.origin_port,
                destination=l.destination_port,
                distance_nm=l.distance_nm,
                min_speed=vessel.min_speed_knots if vessel else 12,
                max_speed=vessel.max_speed_knots if vessel else 24,
                design_speed=vessel.design_speed_knots if vessel else 20,
                canal_transit_hours=l.canal_transit_hours,
            )
            for l in (route.legs[:4] if route else [])
        ]
        schedule = ScheduleConstraint(
            total_available_hours=sum(l.distance_nm / 18 for l in (route.legs[:4] if route else [])) * 1.08,
            delay_penalty_per_hour=overrides.get("delay_penalty_per_hour", 8000.0),
        )
        problem = SpeedOptimizationProblem(
            ProblemConfig(
                name=name,
                parameters={
                    "solver": overrides.get("solver", "analytic"),
                    "fuel_price_per_ton": scenario["fuel_price_per_ton"],
                    "fuel_cons_at_design": vessel.fuel_consumption_at_design if vessel else 150.0,
                    "time_value_factor": overrides.get("time_value_factor", 2500.0),
                },
            )
        )
        problem.configure(legs=legs, schedule=schedule)
        return problem, {"route": route.id if route else "", "legs": len(legs)}

    if name == "vessel_deployment":
        from ..optimization.problems.vessel_deployment import (
            RouteRequirement,
            VesselDeploymentProblem,
        )

        requirements = []
        for idx, route in enumerate(list(loader.routes.values())[:5]):
            requirements.append(
                RouteRequirement(
                    route_id=route.id,
                    name=route.name,
                    round_trip_distance_nm=max(route.total_distance_nm() * 2, 1),
                    port_hours=max(route.total_port_time_hours(), 48.0),
                    required_frequency=route.weekly_frequency,
                    min_capacity_teu=max(route.vessel_requirements.get("min_teu", 0), 1000),
                    max_capacity_teu=route.vessel_requirements.get("max_teu", 24000),
                    current_capacity_teu=route.required_vessels() * 1000 * scenario["demand_multiplier"],
                    priority=idx + 1,
                )
            )
        problem = VesselDeploymentProblem(
            ProblemConfig(name=name, parameters={"solver": overrides.get("solver", "heuristic")})
        )
        problem.configure(routes=requirements, vessel_types=_vessel_type_options(loader))
        return problem, {"routes": len(requirements), "vessel_types": len(_vessel_type_options(loader))}

    if name == "bunkering_strategy":
        from ..optimization.problems.bunkering_strategy import (
            BunkeringStrategyProblem,
            PortBunkerInfo,
            TankConfig,
            VoyageSegment,
        )

        route = _first_route(loader)
        vessel = _first_vessel(loader)
        ports = _route_ports(loader, route)[:6]
        port_infos = [
            PortBunkerInfo(
                port_code=p.code,
                port_name=p.name,
                vlsfo_price=scenario["fuel_price_per_ton"] + i * 18,
                hfo_price=max(scenario["fuel_price_per_ton"] - 40, 1) + i * 16,
                mgo_price=scenario["fuel_price_per_ton"] + 180 + i * 20,
                is_scheduled=True,
                is_eca_port=p.region.value in {"北欧", "美西", "美东"},
            )
            for i, p in enumerate(ports)
        ]
        cons = (vessel.fuel_consumption_at_design if vessel else 120.0) / 24
        segments = [
            VoyageSegment(
                from_port=leg.origin_port,
                to_port=leg.destination_port,
                distance_nm=leg.distance_nm,
                estimated_speed=18.0,
                fuel_cons_per_hour_hfo=cons * 0.92,
                fuel_cons_per_hour_vlsfo=cons,
            )
            for leg in (route.legs[: max(0, len(port_infos) - 1)] if route else [])
        ]
        problem = BunkeringStrategyProblem(
            ProblemConfig(
                name=name,
                parameters={
                    "fuel_type": overrides.get("fuel_type", "VLSFO"),
                    "min_safety_margin_tons": overrides.get("min_safety_margin_tons", 300.0),
                },
            )
        )
        problem.configure(
            ports=port_infos,
            segments=segments,
            tank_config=TankConfig(tank_capacity_tons=5000.0, min_safety_margin_tons=300.0),
        )
        return problem, {"ports": len(port_infos), "segments": len(segments)}

    if name == "cargo_routing":
        from ..optimization.problems.cargo_routing import (
            CargoRoutingProblem,
            CommodityDemand,
            NetworkArc,
        )

        arcs = [
            NetworkArc(
                origin=item["leg"].origin_port,
                destination=item["leg"].destination_port,
                capacity_teu=5000,
                transit_time_days=max(item["leg"].transit_time_hours / 24, 0.1),
                cost_per_teu=max(item["leg"].distance_nm * 0.18, 80),
            )
            for item in _world_legs(loader, 16)
        ]
        commodities = []
        for route in list(loader.routes.values())[:5]:
            if len(route.rotation) >= 2:
                commodities.append(
                    CommodityDemand(
                        origin=route.rotation[0],
                        destination=route.rotation[-1],
                        demand_teu=(900 + 100 * len(commodities)) * scenario["demand_multiplier"],
                        revenue_per_teu=1400,
                        max_delivery_days=42,
                    )
                )
        problem = CargoRoutingProblem(
            ProblemConfig(name=name, parameters={"solver": overrides.get("solver", "ksp")})
        )
        problem.configure(arcs=arcs, commodities=commodities)
        return problem, {"arcs": len(arcs), "commodities": len(commodities)}

    if name == "slot_allocation":
        from ..optimization.problems.slot_allocation import (
            BookingRequest,
            SegmentInfo,
            SlotAllocationProblem,
        )

        route = _first_route(loader)
        segments = [
            SegmentInfo(
                segment_id=f"{leg.origin_port}-{leg.destination_port}",
                origin=leg.origin_port,
                destination=leg.destination_port,
                capacity_teu=2400,
                booked_teu=800,
            )
            for leg in (route.legs[:5] if route else [])
        ]
        bookings = []
        if route:
            for i in range(min(4, max(1, len(route.rotation) - 1))):
                bookings.append(
                    BookingRequest(
                        booking_id=f"BKG-{i+1}",
                        origin=route.rotation[i],
                        destination=route.rotation[-1],
                        teu=(180 + i * 40) * scenario["demand_multiplier"],
                        revenue=450000 + i * 50000,
                        penalty=30000,
                        priority=i + 1,
                    )
                )
        problem = SlotAllocationProblem(ProblemConfig(name=name, parameters={"solver": "heuristic"}))
        problem.configure(segments=segments, bookings=bookings)
        return problem, {"segments": len(segments), "bookings": len(bookings)}

    if name == "empty_container_repositioning":
        from ..optimization.problems.empty_container import (
            EmptyContainerRepositioningProblem,
            PortBalance,
            RepoRouteInfo,
        )

        ports = _route_ports(loader)[:6]
        balances = [
            PortBalance(
                port_id=p.code,
                surplus_teu=(600 if i % 2 == 0 else -500) * scenario["demand_multiplier"],
                storage_cost=8 + i,
                is_overflow=i % 2 == 0,
            )
            for i, p in enumerate(ports)
        ]
        routes = []
        for i in range(max(0, len(ports) - 1)):
            routes.append(
                RepoRouteInfo(
                    origin=ports[i].code,
                    destination=ports[i + 1].code,
                    transit_days=4 + i,
                    cost_per_teu=160 + i * 20,
                    capacity_teu=700,
                )
            )
        problem = EmptyContainerRepositioningProblem(
            ProblemConfig(name=name, parameters={"solver": "greedy"})
        )
        problem.configure(ports=balances, routes=routes)
        return problem, {"ports": len(balances), "routes": len(routes)}

    if name == "port_calling":
        from ..optimization.problems.port_calling import PortCallingProblem, PortCandidate, VoyageConstraint

        ports = _route_ports(loader)[:7]
        candidates = [
            PortCandidate(
                port_id=p.code,
                port_name=p.name,
                gross_revenue=250000 + i * 65000,
                calling_cost=60000 + p.congestion_factor * scenario["congestion_multiplier"] * 12000,
                cargo_volume_teu=(350 + i * 80) * scenario["demand_multiplier"],
                is_mandatory=i in (0, len(ports) - 1),
                strategic_weight=1.0 + i * 0.08,
            )
            for i, p in enumerate(ports)
        ]
        problem = PortCallingProblem(ProblemConfig(name=name, parameters={"solver": "heuristic"}))
        problem.configure(
            ports=candidates,
            voyage_constraint=VoyageConstraint(min_calls=3, max_calls=max(3, min(6, len(candidates)))),
        )
        return problem, {"candidate_ports": len(candidates)}

    if name == "schedule_buffer":
        from ..optimization.problems.schedule_buffer import (
            ScheduleBufferProblem,
            ScheduleConstraint,
            SegmentDelayProfile,
        )

        route = _first_route(loader)
        segments = [
            SegmentDelayProfile(
                segment_id=f"{leg.origin_port}-{leg.destination_port}",
                origin=leg.origin_port,
                destination=leg.destination_port,
                base_transit_hours=leg.transit_time_hours,
                mean_delay_hours=(4 + i * 1.5) * scenario["congestion_multiplier"],
                std_delay_hours=2 + i * 0.5,
                cost_per_hour=1000,
                delay_penalty_per_hour=3500,
            )
            for i, leg in enumerate(route.legs[:6] if route else [])
        ]
        problem = ScheduleBufferProblem(
            ProblemConfig(
                name=name,
                parameters={
                    "solver": "service_level",
                    "max_cycle_days": 42,
                    "reliability_target": scenario["reliability_target"],
                },
            )
        )
        problem.configure(
            segments=segments,
            constraint=ScheduleConstraint(max_cycle_days=42, min_schedule_reliability=scenario["reliability_target"]),
        )
        return problem, {"segments": len(segments)}

    if name == "emission_control":
        from ..optimization.problems.emission_control import (
            EmissionControlProblem,
            FuelOption,
            RegulationTarget,
            VesselEmissionProfile,
        )

        vessels = [
            VesselEmissionProfile(
                vessel_id=v.imo,
                vessel_type=v.vessel_type.value,
                design_speed_knots=v.design_speed_knots,
                fuel_consumption_tpd=v.fuel_consumption_at_design,
                co2_per_ton_fuel=3.114,
                installed_scrubber=False,
                eedi=v.eedi or 15.0,
            )
            for v in list(loader.vessels.values())[:6]
        ]
        fuels = [
            FuelOption("HFO", 520, 3.114, 3.5, 0.95),
            FuelOption("VLSFO", 620, 3.114, 0.5, 0.98),
            FuelOption("LNG", 780, 2.75, 0.0, 0.45),
        ]
        problem = EmissionControlProblem(
            ProblemConfig(
                name=name,
                parameters={
                    "solver": "cost_optimal",
                    "cii_reduction_pct": 18,
                    "carbon_price": scenario["carbon_price"],
                },
            )
        )
        problem.configure(
            vessels=vessels,
            fuel_options=fuels,
            regulation=RegulationTarget(
                year=2026,
                cii_target=13.0,
                cii_reduction_rate=0.18,
                carbon_price=scenario["carbon_price"],
            ),
        )
        return problem, {"vessels": len(vessels), "fuel_options": len(fuels)}

    if name == "lsndp":
        from ..optimization.problems.lsndp import (
            DemandPair,
            LinerShippingNetworkDesignProblem,
            PortCandidate,
            VesselTypeOption,
        )

        ports = list(loader.ports.values())[:8]
        port_candidates = [
            PortCandidate(
                code=p.code,
                name=p.name,
                demand_teu=(500 + i * 140) * scenario["demand_multiplier"],
                port_charge_per_call=p.pilotage_charge + p.towage_charge,
                min_weekly_calls=0,
                max_weekly_calls=3,
            )
            for i, p in enumerate(ports)
        ]
        vessel_options = [
            VesselTypeOption(
                type_name=opt.type_name,
                capacity_teu=opt.capacity_teu,
                design_speed_knots=opt.design_speed_knots,
                fuel_consumption_day=opt.fuel_cons_day,
                daily_operating_cost=opt.op_cost_per_day,
                max_vessels_available=opt.available_owned + 2,
            )
            for opt in _vessel_type_options(loader)[:4]
        ]
        demands = [
            DemandPair(ports[0].code, ports[-1].code, 1200 * scenario["demand_multiplier"], 1500),
            DemandPair(ports[1].code, ports[-2].code, 800 * scenario["demand_multiplier"], 1200),
        ] if len(ports) >= 4 else []
        problem = LinerShippingNetworkDesignProblem(
            ProblemConfig(name=name, parameters={"solver_mode": "heuristic"})
        )
        problem.configure(port_candidates=port_candidates, vessel_options=vessel_options, demands=demands)
        return problem, {"ports": len(port_candidates), "demands": len(demands)}

    raise ValueError(f"Unsupported optimization problem: {name}")


def run_problem_from_world(name: str, loader: DataLoader, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    problem, scope = configure_problem_from_world(name, loader, overrides)
    desc = problem.describe()
    scenario = scenario_from_overrides(overrides)
    started = perf_counter()
    result: ProblemResult = problem.solve()
    elapsed = perf_counter() - started
    return {
        "problem": name,
        "description": desc.get("description", ""),
        "objective_description": desc.get("objective", ""),
        "status": result.solver_status or ("optimal" if result.success else "failed"),
        "success": result.success,
        "objective": result.objective_value,
        "variables": _jsonify(result.decision_variables),
        "simulation_inputs": _jsonify(result.simulation_inputs or problem.to_simulation_inputs(result)),
        "message": result.message,
        "solve_time_seconds": result.solve_time_seconds or elapsed,
        "world_scope": scope,
        "parameters": desc.get("parameters", []),
        "lineage": analysis_lineage("optimization", scenario, scope),
        "scenario": scenario,
        "world": world_snapshot(loader),
    }


def _date_series(days: int = 8):
    base = date(2026, 1, 1)
    return [(base + timedelta(days=i * 7)).isoformat() for i in range(days)]


def configure_predictor_from_world(name: str, loader: DataLoader, overrides: dict[str, Any] | None = None):
    overrides = overrides or {}
    scenario = scenario_from_overrides(overrides)
    route = _first_route(loader)
    vessel = _first_vessel(loader)

    if name == "demand_forecast":
        from ..ml.models.demand_forecast import DemandForecastPredictor, ForecastInput, HistoricalDemand

        origin = route.rotation[0] if route else "CNSHA"
        dest = route.rotation[-1] if route else "NLRTM"
        history = [
            HistoricalDemand(
                route.id if route else "R1",
                origin,
                dest,
                dt,
                (900 + i * 55) * scenario["demand_multiplier"],
                "headhaul",
            )
            for i, dt in enumerate(_date_series())
        ]
        inputs = [
            ForecastInput(
                route_id=route.id if route else "R1",
                origin=origin,
                destination=dest,
                forecast_horizon_days=overrides.get("forecast_horizon_days", 14),
            )
        ]
        predictor = DemandForecastPredictor(PredictorConfig(name=name, parameters={"method": "statistical"}))
        predictor.configure(history, inputs)
        return predictor, {"route": route.id if route else "", "history_points": len(history)}

    if name == "delay_prediction":
        from ..ml.models.delay_prediction import DelayPredictionInput, DelayPredictionPredictor, PortCallRecord

        ports = _route_ports(loader)[:4]
        history = [
            PortCallRecord(
                port_id=p.code,
                vessel_type=vessel.vessel_type.value if vessel else "ULCS",
                arrival_date=dt,
                waiting_hours=3 + i,
                berthing_hours=18 + i * 2,
                vessel_teu=vessel.capacity_teu if vessel else 12000,
                cargo_teu=(800 + i * 120) * scenario["demand_multiplier"],
            )
            for i, (p, dt) in enumerate(zip(ports * 3, _date_series(12)))
        ]
        inputs = [
            DelayPredictionInput(
                port_id=p.code,
                vessel_type=vessel.vessel_type.value if vessel else "ULCS",
                vessel_teu=vessel.capacity_teu if vessel else 12000,
                expected_cargo_teu=1000 * scenario["demand_multiplier"],
                season="summer",
                congestion_index=min(p.congestion_factor / 2 * scenario["congestion_multiplier"], 1),
                weather_severity=0.2,
            )
            for p in ports[:2]
        ]
        predictor = DelayPredictionPredictor(PredictorConfig(name=name))
        predictor.configure(history, inputs)
        return predictor, {"ports": len(inputs), "history_points": len(history)}

    if name == "eta_estimation":
        from ..ml.models.eta_estimation import ETAPredictionInput, ETAEstimationPredictor

        leg = route.legs[0] if route and route.legs else None
        inputs = [
            ETAPredictionInput(
                vessel_id=vessel.imo if vessel else "V1",
                origin_port=leg.origin_port if leg else "CNSHA",
                destination_port=leg.destination_port if leg else "SGSIN",
                total_distance_nm=leg.distance_nm if leg else 1200,
                design_speed_knots=vessel.design_speed_knots if vessel else 20,
                current_position_ratio=0.25,
                weather_factor=1.05,
                port_congestion_hours=4 * scenario["congestion_multiplier"],
            )
        ]
        predictor = ETAEstimationPredictor(PredictorConfig(name=name))
        predictor.configure(inputs)
        return predictor, {"voyages": len(inputs)}

    if name == "speed_recommendation":
        from ..ml.models.speed_recommendation import SpeedRecommendationInput, SpeedRecommendationPredictor

        leg = route.legs[0] if route and route.legs else None
        inputs = [
            SpeedRecommendationInput(
                vessel_id=vessel.imo if vessel else "V1",
                vessel_type=vessel.vessel_type.value if vessel else "ULCS",
                design_speed_knots=vessel.design_speed_knots if vessel else 22,
                max_speed_knots=vessel.max_speed_knots if vessel else 25,
                econ_speed_knots=vessel.min_speed_knots + 4 if vessel else 18,
                remaining_distance_nm=leg.distance_nm if leg else 500,
                available_hours=max((leg.distance_nm if leg else 500) / 18, 1),
                fuel_price_per_ton=scenario["fuel_price_per_ton"],
                daily_fuel_consumption_tpd=vessel.fuel_consumption_at_design if vessel else 100,
                weather_factor=1.0,
                load_factor=0.82,
            )
        ]
        predictor = SpeedRecommendationPredictor(PredictorConfig(name=name))
        predictor.configure(inputs)
        return predictor, {"vessels": len(inputs)}

    if name == "anomaly_detection":
        from ..ml.models.anomaly_detection import AnomalyDetectionPredictor, DataPoint

        values = [100, 102, 101, 98, 99, 150, 103, 101, 100, 99, 102, 101]
        data = [
            DataPoint(dt, "fuel_consumption", value, vessel.imo if vessel else "V1", "vessel_operation")
            for dt, value in zip(_date_series(12), values)
        ]
        predictor = AnomalyDetectionPredictor(
            PredictorConfig(name=name, parameters={"threshold": 2.5, "method": "zscore"})
        )
        predictor.configure(data)
        return predictor, {"metric": "fuel_consumption", "points": len(data)}

    if name == "fuel_consumption":
        from ..ml.models.fuel_consumption import (
            FuelConsumptionPredictor,
            VesselFuelProfile,
            VoyageSegment,
        )

        profile = VesselFuelProfile(
            vessel_id=vessel.imo if vessel else "V1",
            main_engine_power_kw=max((vessel.capacity_teu if vessel else 10000) * 2.5, 10000),
            design_speed_knots=vessel.design_speed_knots if vessel else 22,
            fuel_consumption_tpd_design=vessel.fuel_consumption_at_design if vessel else 100,
        )
        leg = route.legs[0] if route and route.legs else None
        segments = [
            VoyageSegment(
                vessel_id=profile.vessel_id,
                distance_nm=leg.distance_nm if leg else 1200,
                planned_speed_knots=18,
                load_factor=0.8,
                weather_factor=1.05,
            )
        ]
        predictor = FuelConsumptionPredictor(PredictorConfig(name=name))
        predictor.configure({profile.vessel_id: profile}, segments)
        return predictor, {"segments": len(segments)}

    if name == "container_flow":
        from ..ml.models.container_flow import ContainerFlowPredictor, FlowPredictionInput, FlowRecord

        origin = route.rotation[0] if route else "CNSHA"
        dest = route.rotation[-1] if route else "NLRTM"
        history = [
            FlowRecord(origin, dest, dt, (700 + i * 35) * scenario["demand_multiplier"], "export")
            for i, dt in enumerate(_date_series(10))
        ]
        inputs = [FlowPredictionInput(origin, dest, forecast_months=3, trade_growth_pct=scenario["demand_growth_pct"])]
        predictor = ContainerFlowPredictor(PredictorConfig(name=name, parameters={"method": "timeseries"}))
        predictor.configure(history, inputs)
        return predictor, {"od_pairs": len(inputs), "history_points": len(history)}

    raise ValueError(f"Unsupported ML predictor: {name}")


def _primary_prediction_value(predictions: Any) -> float:
    if not isinstance(predictions, dict):
        return float(predictions) if isinstance(predictions, (int, float)) else 0.0
    for key in (
        "total_fuel_tons",
        "total_predicted_teu",
        "num_anomalies",
        "num_recommendations",
        "avg_delay_hours",
        "avg_eta_hours",
    ):
        value = predictions.get(key)
        if isinstance(value, (int, float)):
            return float(value)
    for value in predictions.values():
        if isinstance(value, (int, float)):
            return float(value)
    return 0.0


def run_predictor_from_world(name: str, loader: DataLoader, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    predictor, scope = configure_predictor_from_world(name, loader, overrides)
    desc = predictor.describe()
    scenario = scenario_from_overrides(overrides)
    started = perf_counter()
    result: PredictionResult = predictor.predict()
    elapsed = perf_counter() - started
    return {
        "predictor": name,
        "description": desc.get("description", ""),
        "task": desc.get("task", ""),
        "success": result.success,
        "prediction": _primary_prediction_value(result.predictions),
        "confidence": result.confidence,
        "predictions": _jsonify(result.predictions),
        "feature_importance": _jsonify(result.feature_importance),
        "model_info": _jsonify(result.model_info),
        "message": result.message,
        "execution_time_seconds": result.execution_time_seconds or elapsed,
        "world_scope": scope,
        "parameters": desc.get("parameters", []),
        "lineage": analysis_lineage("ml", scenario, scope),
        "scenario": scenario,
        "world": world_snapshot(loader),
    }
