"""
空箱调运问题 (Empty Container Repositioning Problem)

问题描述：
  由于贸易不平衡，一些港口空箱积压，另一些港口空箱短缺。
  需要决定将空箱从盈余港调运到短缺港的方式和数量，
  在运力和时间约束下最小化总调运成本。

数学模型：
  - 港口集合 P = {p1, p2, ...}
  - 每个港口有：空箱供给量 supply_p，空箱需求量 demand_p
  - 航段集合 S，每个航段有容量 capacity_s 和单位运价 cost_s
  - 决策变量 x_{p,q}：从 p 调运到 q 的空箱数量
  - 目标: min ∑(调运量 × 单位调运成本) + 短缺惩罚
  - 约束:
    * 供给约束：∑x_{p,q} ≤ supply_p
    * 需求约束：∑x_{p,q} ≥ demand_q（可部分满足）
    * 航段容量约束
    * 调运时间窗（可选）

求解方法：
  - 精确解：线性规划 (scipy/pulp)
  - 启发式：就近匹配 + 贪婪
  - 网络流模型：最小费用流
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class PortBalance:
    """港口空箱平衡信息"""
    port_id: str
    surplus_teu: float       # 空箱盈余（正=多余，负=短缺）
    storage_cost: float      # 单位存储成本 ($/TEU/天)
    is_overflow: bool = False  # 是否堆场爆满


@dataclass
class RepoRouteInfo:
    """调运路径信息"""
    origin: str
    destination: str
    transit_days: float
    cost_per_teu: float
    capacity_teu: float      # 该路径的可用运力
    is_reefer: bool = False  # 是否需要冷藏箱能力


@dataclass
class VesselSchedule:
    """船舶航次信息（用于搭载空箱）"""
    voyage_id: str
    origin: str
    destination: str
    departure_day: int
    available_slots: float   # 剩余可用舱位 (TEU)
    slot_cost_per_teu: float


class EmptyContainerRepositioningProblem(BaseProblem[dict]):
    """
    空箱调运问题求解器

    支持两种求解模式：
    1. lp: 线性规划 (scipy.linprog)
    2. greedy: 就近匹配贪婪算法
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._ports: list[PortBalance] = []
        self._routes: list[RepoRouteInfo] = []
        self._vessels: list[VesselSchedule] = []

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="solver", type="categorical", default="greedy",
                             description="求解器: lp, greedy"),
            ProblemParameter(name="shortage_penalty", type="continuous", default=500.0,
                             min_value=0, max_value=10000,
                             description="短缺惩罚 ($/TEU)"),
            ProblemParameter(name="max_reposition_days", type="integer", default=14,
                             min_value=1, max_value=60,
                             description="最大调运时间（天）"),
            ProblemParameter(name="use_vessel_schedule", type="categorical",
                             default="false",
                             description="是否使用船舶航次表"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最小化总成本 = ∑(调运量 × 单位运价) + ∑(短缺量 × 短缺惩罚)"
        )

    def configure(self, ports: list[PortBalance], routes: list[RepoRouteInfo],
                  vessels: Optional[list[VesselSchedule]] = None):
        """配置港口平衡信息和调运路径"""
        self._ports = ports
        self._routes = routes
        if vessels:
            self._vessels = vessels

    def _solve_lp(self) -> ProblemResult[dict]:
        """使用线性规划求解"""
        try:
            import numpy as np
            from scipy.optimize import linprog
        except ImportError:
            logger.warning("scipy not available, falling back to greedy")
            return self._solve_greedy()

        start_ts = time.time()

        # 分离盈余港和短缺港
        surplus_ports = [p for p in self._ports if p.surplus_teu > 0]
        shortage_ports = [p for p in self._ports if p.surplus_teu < 0]

        n_supply = len(surplus_ports)
        n_demand = len(shortage_ports)

        if n_supply == 0 or n_demand == 0:
            return ProblemResult[dict](
                success=True, objective_value=0.0,
                decision_variables={"repositioning_plan": [], "message": "无需调运"},
                message="无需空箱调运",
            )

        # 变量: x[p][q] 从盈余港p到短缺港q的调运量
        var_names = []
        c_costs = []
        for si, sp in enumerate(surplus_ports):
            for di, dp in enumerate(shortage_ports):
                # 查找是否有直达路径
                route_cost = None
                for r in self._routes:
                    if r.origin == sp.port_id and r.destination == dp.port_id:
                        route_cost = r.cost_per_teu
                        break
                if route_cost is None:
                    # 无直达航线，使用高价（不鼓励）
                    route_cost = self.config.get("shortage_penalty", 500) * 2
                var_names.append((si, di))
                c_costs.append(route_cost)

        num_vars = len(var_names)
        if num_vars == 0:
            return ProblemResult[dict](
                success=True, objective_value=0.0,
                message="无可用调运路径",
            )

        shortage_penalty = self.config.get("shortage_penalty", 500.0)

        # 约束矩阵
        # A_eq: 供应约束（每个盈余港的调出量 ≤ 供应量）
        # A_ub2: 需求约束（每个短缺港的调入量 ≥ 需求量，可向上）
        n_supply_eq = n_supply
        n_demand_ub = n_demand

        A_eq = np.zeros((n_supply_eq, num_vars))
        b_eq = np.array([sp.surplus_teu for sp in surplus_ports])

        A_ub = np.zeros((n_demand_ub, num_vars))
        b_ub = np.array([-dp.surplus_teu for dp in shortage_ports])

        for vi, (si, di) in enumerate(var_names):
            A_eq[si, vi] = 1.0

        for vi, (si, di) in enumerate(var_names):
            A_ub[di, vi] = -1.0  # 负号: 调运量 ≥ 需求量

        bounds = [(0, None)] * num_vars

        result = linprog(c_costs, A_eq=A_eq, b_eq=b_eq,
                         A_ub=A_ub, b_ub=b_ub,
                         bounds=bounds, method='highs')

        elapsed = time.time() - start_ts

        if result.success:
            repositioning_plan = []
            total_moved = 0.0
            total_cost = 0.0

            for vi, (si, di) in enumerate(var_names):
                qty = result.x[vi]
                if qty > 1e-6:
                    repositioning_plan.append({
                        "from_port": surplus_ports[si].port_id,
                        "to_port": shortage_ports[di].port_id,
                        "quantity_teu": qty,
                        "unit_cost": c_costs[vi],
                        "total_cost": qty * c_costs[vi],
                    })
                    total_moved += qty
                    total_cost += qty * c_costs[vi]

            # 计算短缺量
            shortage_map = {}
            for dp in shortage_ports:
                moved_in = sum(
                    item["quantity_teu"]
                    for item in repositioning_plan
                    if item["to_port"] == dp.port_id
                )
                shortage = max(0, -dp.surplus_teu - moved_in)
                if shortage > 0:
                    shortage_map[dp.port_id] = shortage
                    total_cost += shortage * shortage_penalty

            # 计算盈余港剩余
            surplus_remaining = {}
            for sp in surplus_ports:
                moved_out = sum(
                    item["quantity_teu"]
                    for item in repositioning_plan
                    if item["from_port"] == sp.port_id
                )
                surplus_remaining[sp.port_id] = sp.surplus_teu - moved_out

            return ProblemResult[dict](
                success=True,
                objective_value=total_cost,
                decision_variables={
                    "repositioning_plan": repositioning_plan,
                    "total_moved_teu": total_moved,
                    "total_cost": total_cost,
                    "shortage_penalty": shortage_penalty,
                    "shortages": shortage_map,
                    "surplus_remaining": surplus_remaining,
                },
                simulation_inputs={
                    "repositioning_plan": {
                        f"{item['from_port']}->{item['to_port']}": item["quantity_teu"]
                        for item in repositioning_plan
                    },
                    "port_balance_after": {
                        p.port_id: {
                            "original_surplus": p.surplus_teu,
                            "remaining": surplus_remaining.get(p.port_id, p.surplus_teu),
                        }
                        for p in surplus_ports
                    },
                },
                solve_time_seconds=elapsed,
                solver_status="optimal",
                message=(
                    f"LP 求解完成：调运 {total_moved:.0f} TEU, "
                    f"总成本 ${total_cost:,.0f}"
                ),
            )
        else:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                solve_time_seconds=elapsed,
                message=f"LP 求解失败: {result.message}",
            )

    def _solve_greedy(self) -> ProblemResult[dict]:
        """
        贪婪算法：从最近的盈余港匹配短缺港
        """
        start_ts = time.time()

        # 构建路径成本矩阵
        route_costs = {}
        for r in self._routes:
            route_costs[(r.origin, r.destination)] = {
                "cost": r.cost_per_teu,
                "capacity": r.capacity_teu,
                "transit_days": r.transit_days,
            }

        surplus = {p.port_id: p.surplus_teu for p in self._ports if p.surplus_teu > 0}
        shortage = {p.port_id: -p.surplus_teu for p in self._ports if p.surplus_teu < 0}

        shortage_penalty = self.config.get("shortage_penalty", 500.0)
        max_days = self.config.get("max_reposition_days", 14)

        repositioning_plan = []
        total_cost = 0.0
        total_moved = 0.0
        shortages_remaining = dict(shortage)

        # 为每个短缺港找到最近的盈余港
        for demand_port, demand_qty in sorted(
            shortage.items(), key=lambda x: -x[1]
        ):
            remaining_demand = demand_qty

            # 找到可达的盈余港，按成本排序
            candidate_suppliers = []
            for supply_port, supply_qty in surplus.items():
                if supply_qty <= 1e-6:
                    continue
                key = (supply_port, demand_port)
                if key in route_costs:
                    rc = route_costs[key]
                    if rc["transit_days"] <= max_days:
                        candidate_suppliers.append((
                            supply_port,
                            min(supply_qty, rc["capacity"]),
                            rc["cost"],
                        ))

            # 按成本排序
            candidate_suppliers.sort(key=lambda x: x[2])

            for supply_port, available, cost in candidate_suppliers:
                if remaining_demand <= 1e-6 or surplus.get(supply_port, 0) <= 1e-6:
                    continue

                qty = min(remaining_demand, surplus[supply_port])
                if qty > 0:
                    repositioning_plan.append({
                        "from_port": supply_port,
                        "to_port": demand_port,
                        "quantity_teu": qty,
                        "unit_cost": cost,
                        "total_cost": qty * cost,
                    })
                    total_moved += qty
                    total_cost += qty * cost
                    surplus[supply_port] -= qty
                    remaining_demand -= qty

            shortages_remaining[demand_port] = remaining_demand

        # 对未满足的需求加短缺惩罚
        for port, remaining in shortages_remaining.items():
            if remaining > 1e-6:
                total_cost += remaining * shortage_penalty

        elapsed = time.time() - start_ts

        return ProblemResult[dict](
            success=True,
            objective_value=total_cost,
            decision_variables={
                "repositioning_plan": repositioning_plan,
                "total_moved_teu": total_moved,
                "total_cost": total_cost,
                "shortages": {k: v for k, v in shortages_remaining.items() if v > 1e-6},
            },
            simulation_inputs={
                "repositioning_plan": {
                    f"{item['from_port']}->{item['to_port']}": {
                        "qty_teu": item["quantity_teu"],
                        "cost": item["total_cost"],
                    }
                    for item in repositioning_plan
                },
                "unmet_demand": shortages_remaining,
            },
            solve_time_seconds=elapsed,
            solver_status="greedy",
            message=(
                f"调运完成：移动 {total_moved:.0f} TEU, "
                f"成本 ${total_cost:,.0f}"
            ),
        )

    def solve(self) -> ProblemResult[dict]:
        if not self._ports:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置港口信息",
            )

        solver = self.config.get("solver", "greedy")
        if solver == "lp":
            return self._solve_lp()
        return self._solve_greedy()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return dict(r.simulation_inputs)
