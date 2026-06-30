"""
班轮航运网络设计问题 (Liner Shipping Network Design Problem, LSNDP)

问题描述：
  确定航线网络结构（挂靠港顺序、船型选择、船队规模），
  以最小化运营成本并满足货运需求。

目标函数：
  min ∑(船舶固定成本) + ∑(航段燃油成本) + ∑(港口费用) - ∑(货运收入)

决策变量：
  1. 航线设计：港口挂靠顺序、是否开通某航线
  2. 船型分配：每条航线分配什么类型/大小的船舶
  3. 船队规模：各航线需要多少艘船维持班期频率

求解方法：
  - 混合整数线性规划 (MILP) 为主
  - 小规模：精确求解 (pulp/or-tools)
  - 大规模：列生成或启发式
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass, field

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class PortCandidate:
    """候选港口"""
    code: str
    name: str
    demand_teu: float = 0.0      # 进出港总需求
    port_charge_per_call: float = 50000.0  # 单次挂靠港口费用
    min_weekly_calls: int = 0    # 最低周挂靠次数
    max_weekly_calls: int = 7    # 最高周挂靠次数


@dataclass
class VesselTypeOption:
    """可选船型"""
    type_name: str               # "ULCS", "NPX", "PX", "SPX", "FEEDER"
    capacity_teu: float
    design_speed_knots: float
    fuel_consumption_day: float  # 吨/天
    daily_operating_cost: float  # 万美元/天
    fuel_price_per_ton: float = 600.0
    charter_rate: float = 0.0    # 万美元/天
    max_vessels_available: int = 20


@dataclass
class DemandPair:
    """OD 需求对"""
    origin: str
    destination: str
    demand_teu: float
    freight_rate_per_teu: float


class LinerShippingNetworkDesignProblem(BaseProblem[dict]):
    """
    班轮航运网络设计问题求解器

    核心权衡：
      - 更多航线 = 更好覆盖需求 vs 更高固定成本
      - 更大船舶 = 更低单位成本 vs 更低频率和更高港口成本
      - 更多船舶 = 更高频率 vs 更高资本支出
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._candidate_ports: list[PortCandidate] = []
        self._vessel_options: list[VesselTypeOption] = []
        self._demands: list[DemandPair] = []
        self._max_routes: int = 10
        self._max_ports_per_route: int = 8
        self._weekly_frequency: int = 1  # 周班

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="max_routes", type="integer", default=10,
                             min_value=1, max_value=50,
                             description="最大候选航线数量"),
            ProblemParameter(name="max_ports_per_route", type="integer", default=8,
                             min_value=2, max_value=20,
                             description="每条航线的最大港口数"),
            ProblemParameter(name="weekly_frequency", type="integer", default=1,
                             min_value=1, max_value=7,
                             description="周班频率（每周班次数）"),
            ProblemParameter(name="solver_mode", type="categorical", default="heuristic",
                             description="求解模式: exact=精确MILP, heuristic=启发式"),
            ProblemParameter(name="fuel_price_per_ton", type="continuous", default=600.0,
                             min_value=100.0, max_value=2000.0,
                             description="燃油价格 ($/吨)"),
            ProblemParameter(name="max_sailing_distance_nm", type="continuous", default=12000.0,
                             min_value=1000.0, max_value=25000.0,
                             description="最大单段航行距离 (海里)"),
            ProblemParameter(name="min_port_distance_nm", type="continuous", default=200.0,
                             min_value=50.0, max_value=2000.0,
                             description="港口间最小距离 (海里)"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最小化总运营成本 = "
            "∑(航线船舶固定成本) + ∑(航段燃油成本) + ∑(挂靠港口费) "
            "- ∑(货运收入)"
        )

    def configure(
        self,
        port_candidates: list[PortCandidate],
        vessel_options: list[VesselTypeOption],
        demands: list[DemandPair],
    ):
        """配置问题数据"""
        self._candidate_ports = port_candidates
        self._vessel_options = vessel_options
        self._demands = demands
        if port_candidates:
            self._max_ports_per_route = min(
                self._max_ports_per_route,
                len(port_candidates)
            )

    def _minimum_vessels_for_route(
        self,
        round_trip_distance_nm: float,
        design_speed: float,
        port_hours: float,
        frequency_days: int,
    ) -> int:
        """计算航线所需最少船舶数"""
        sailing_hours = round_trip_distance_nm / design_speed
        total_hours = sailing_hours + port_hours
        cycle_days = total_hours / 24.0
        required = math.ceil(cycle_days / frequency_days)
        return max(required, 1)

    def _heuristic_solve(self) -> ProblemResult[dict]:
        """
        启发式求解：基于贪婪算法构建航线网络
        """
        start_ts = time.time()
        # --- 1. 按需求强度排序港口 ---
        port_demand = {}
        for d in self._demands:
            port_demand[d.origin] = port_demand.get(d.origin, 0) + d.demand_teu
            port_demand[d.destination] = port_demand.get(d.destination, 0) + d.demand_teu

        sorted_ports = sorted(
            self._candidate_ports,
            key=lambda p: port_demand.get(p.code, 0),
            reverse=True
        )

        # --- 2. 为每条航线分配最大的可行船型 ---
        best_vessel = max(
            self._vessel_options,
            key=lambda v: v.capacity_teu / v.daily_operating_cost
        )

        # --- 3. 贪婪构建航线 ---
        routes = []
        used_ports = set()
        # 使用 (origin, destination) 元组作为键
        unassigned_demand: dict[tuple[str, str], float] = {
            (d.origin, d.destination): d.demand_teu for d in self._demands
        }

        route_legs_distance = 8000.0  # 典型干线航距

        for route_idx in range(self._max_routes):
            if len(routes) >= len(sorted_ports) // 2 + 1:
                break

            # 选择起始港口
            start_port = None
            for p in sorted_ports:
                if p.code not in used_ports:
                    start_port = p
                    break

            if start_port is None:
                break

            # 构建港口轮换序列
            route_ports = [start_port.code]
            used_ports.add(start_port.code)
            current = start_port.code

            for _ in range(self._max_ports_per_route - 1):
                # 找未使用且有最大需求连接的下一个港口
                best_next = None
                best_score = -1
                for p in sorted_ports:
                    if p.code in used_ports:
                        continue
                    # 检查是否有需求连接
                    score = 0
                    for d in self._demands:
                        key = (d.origin, d.destination)
                        if d.origin == current and d.destination == p.code:
                            score += unassigned_demand.get(key, 0) * 0.6
                        if d.destination == current and d.origin == p.code:
                            score += unassigned_demand.get(key, 0) * 0.4
                    if score > best_score:
                        best_score = score
                        best_next = p.code

                if best_next is None or best_score < 100:
                    break
                route_ports.append(best_next)
                used_ports.add(best_next)
                current = best_next

            if len(route_ports) < 2:
                continue

            # 计算船队规模
            n_vessels = self._minimum_vessels_for_route(
                route_legs_distance * len(route_ports),
                best_vessel.design_speed_knots,
                len(route_ports) * 24.0,
                7 // self._weekly_frequency
            )

            routes.append({
                "ports": route_ports,
                "vessel_type": best_vessel.type_name,
                "vessel_capacity_teu": best_vessel.capacity_teu,
                "num_vessels": n_vessels,
                "weekly_frequency": self._weekly_frequency,
                "legs": [],
            })

            # 分配需求到该航线
            for d in self._demands:
                key = (d.origin, d.destination)
                if (d.origin in route_ports and d.destination in route_ports
                        and unassigned_demand.get(key, 0) > 0):
                    origin_idx = route_ports.index(d.origin)
                    dest_idx = route_ports.index(d.destination)
                    if origin_idx < dest_idx:
                        assignable = min(
                            unassigned_demand.get(key, 0),
                            best_vessel.capacity_teu * n_vessels * self._weekly_frequency
                        )
                        unassigned_demand[key] = unassigned_demand.get(key, 0) - assignable

        # --- 4. 计算成本 ---
        total_fixed_cost = 0.0
        total_fuel_cost = 0.0
        total_port_cost = 0.0
        total_revenue = 0.0

        for r in routes:
            total_fixed_cost += (
                r["num_vessels"] * best_vessel.daily_operating_cost * 365.0
            )
            total_fuel_cost += (
                r["num_vessels"] * best_vessel.fuel_consumption_day
                * self.config.get("fuel_price_per_ton", 600.0) * 365.0 * 0.6
            )
            total_port_cost += len(r["ports"]) * 50000.0 * 52

        total_revenue = sum(
            max(0, d.demand_teu - unassigned_demand.get((d.origin, d.destination), 0)) * d.freight_rate_per_teu
            for d in self._demands
        )

        total_cost = total_fixed_cost + total_fuel_cost + total_port_cost

        elapsed = time.time() - start_ts
        return ProblemResult[dict](
            success=True,
            objective_value=total_cost - total_revenue,
            decision_variables={
                "routes": routes,
                "unassigned_demand_teu": sum(unassigned_demand.values()),
                "total_capacity_teu": sum(
                    r["vessel_capacity_teu"] * r["num_vessels"]
                    for r in routes
                ),
            },
            simulation_inputs={
                "route_assignments": [
                    {"route_id": f"R{i:03d}", "ports": r["ports"],
                     "vessel_type": r["vessel_type"], "num_vessels": r["num_vessels"]}
                    for i, r in enumerate(routes)
                ],
            },
            solve_time_seconds=elapsed,
            solver_status="heuristic_optimal",
            message=(
                f"构建 {len(routes)} 条航线, "
                f"使用 {best_vessel.type_name} 船型, "
                f"未分配需求 {sum(unassigned_demand.values()):.0f} TEU"
            ),
        )

    def _exact_solve(self) -> ProblemResult[dict]:
        """
        精确求解：使用 MILP (pulp 或 or-tools)
        适用于小规模问题（< 10个港口, < 5种船型）
        """
        start_ts = time.time()
        num_ports = len(self._candidate_ports)
        num_vessel_types = len(self._vessel_options)

        try:
            import pulp
        except ImportError:
            logger.warning("pulp not available, falling back to heuristic")
            return self._heuristic_solve()

        prob = pulp.LpProblem("LSNDP", pulp.LpMinimize)

        # 变量：x[i][j][k] = 航线k是否包含港口i到j的航段，使用船型v
        # 简化：每条航线用一个二元变量表示是否开通
        max_routes = min(self._max_routes, num_ports * (num_ports - 1) // 2)

        route_open = {
            r: pulp.LpVariable(f"route_{r}", cat="Binary")
            for r in range(max_routes)
        }

        port_assign = {
            (p, r): pulp.LvVariable(f"port_{p}_route_{r}", cat="Binary")
            for p in range(num_ports)
            for r in range(max_routes)
        }

        vessel_assign = {
            (r, v): pulp.LpVariable(f"route_{r}_vessel_{v}", cat="Binary")
            for r in range(max_routes)
            for v in range(num_vessel_types)
        }

        # 每条航线最多分配一种船型
        for r in range(max_routes):
            prob += pulp.lpSum([vessel_assign[(r, v)] for v in range(num_vessel_types)]) <= route_open[r]

        # 每条航线最小2个港口，最多max_ports_per_route个港口
        max_ppr = self._max_ports_per_route
        for r in range(max_routes):
            prob += pulp.lpSum([port_assign[(p, r)] for p in range(num_ports)]) >= 2 * route_open[r]
            prob += pulp.lpSum([port_assign[(p, r)] for p in range(num_ports)]) <= max_ppr * route_open[r]

        # 目标函数：最小化总成本
        fixed_cost = pulp.lpSum([
            route_open[r] * 5000000  # 航线固定成本简化
            for r in range(max_routes)
        ])

        operating_cost = pulp.lpSum([
            vessel_assign[(r, v)]
            * self._vessel_options[v].daily_operating_cost * 365.0
            for r in range(max_routes)
            for v in range(num_vessel_types)
        ])

        prob += fixed_cost + operating_cost

        # 求解
        prob.solve(pulp.PULP_CBC_CMD(msg=False))

        elapsed = time.time() - start_ts
        status = pulp.LpStatus[prob.status]

        if status in ("Optimal", "Feasible"):
            active_routes = []
            for r in range(max_routes):
                if pulp.value(route_open[r]) > 0.5:
                    ports = [
                        self._candidate_ports[p].code
                        for p in range(num_ports)
                        if pulp.value(port_assign.get((p, r), 0)) > 0.5
                    ]
                    vessel_idx = next(
                        (v for v in range(num_vessel_types)
                         if pulp.value(vessel_assign.get((r, v), 0)) > 0.5),
                        0
                    )
                    active_routes.append({
                        "ports": sorted(ports),
                        "vessel_type": self._vessel_options[vessel_idx].type_name,
                    })

            return ProblemResult[dict](
                success=True,
                objective_value=pulp.value(prob.objective),
                decision_variables={
                    "routes": active_routes,
                    "num_routes": len(active_routes),
                },
                simulation_inputs={
                    "route_assignments": active_routes,
                },
                solve_time_seconds=elapsed,
                solver_status=status,
                message=f"MILP 求解完成，开通 {len(active_routes)} 条航线",
            )
        else:
            return ProblemResult[dict](
                success=False,
                objective_value=0.0,
                decision_variables={},
                solve_time_seconds=elapsed,
                solver_status=status,
                message=f"MILP 求解失败: {status}",
            )

    def solve(self) -> ProblemResult[dict]:
        if not self._candidate_ports or not self._vessel_options:
            return ProblemResult[dict](
                success=False,
                objective_value=0.0,
                message="未配置港口候选或船型选项",
            )

        solver_mode = self.config.get("solver_mode", "heuristic")
        if solver_mode == "exact":
            return self._exact_solve()
        return self._heuristic_solve()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return {
            "route_network": r.simulation_inputs.get("route_assignments", []),
            "parameters": {
                "max_routes": self._max_routes,
                "weekly_frequency": self._weekly_frequency,
            },
        }
