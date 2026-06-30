"""
船舶部署问题 (Vessel Deployment Problem)

问题描述：
  在给定的航线网络中，将不同类型的船舶分配到各条航线上，
  以最小化总运营成本（含租赁成本），同时满足运力需求和班期要求。

  这是 LSNDP 的下游问题：网络已确定，需要具体分配船队。

目标函数：
  min ∑(船舶运营成本) + ∑(船舶租赁费用) + ∑(缺载惩罚)

决策变量：
  1. 各航线分配的船舶数量（每种船型）
  2. 是否租入/租出船舶
  3. 各航线的实际运力供给

求解方法：
  - 混合整数线性规划 (MILP) — 小到中等规模
  - 启发式分配 — 大规模
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass, field

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class RouteRequirement:
    """航线运力需求"""
    route_id: str
    name: str
    round_trip_distance_nm: float
    port_hours: float                # 往返总港口时间（小时）
    required_frequency: int          # 每周班次数
    min_capacity_teu: float          # 最低运力需求（TEU/周）
    max_capacity_teu: float          # 最高可吸收运力
    current_capacity_teu: float = 0.0  # 当前运力
    priority: int = 1                # 优先级（1=最高）


@dataclass
class VesselAllocationOption:
    """船舶分配选项"""
    type_name: str
    capacity_teu: float
    design_speed_knots: float
    fuel_cons_day: float             # 吨/天
    op_cost_per_day: float           # 万美元/天
    charter_in_cost_per_day: float    # 租入成本（万美元/天）
    available_owned: int = 0         # 自有可用数量
    max_charter_in: int = 10         # 最大租入数量
    max_speed_knots: float = 25.0
    min_speed_knots: float = 12.0


class VesselDeploymentProblem(BaseProblem[dict]):
    """
    船舶部署优化问题

    核心关系：
      - 航线所需船舶数 = ceil(往返时间 / 班期间隔)
      - 航速调整可改变往返时间（航速越高时间越短，但油耗越高）
      - 运力供给 = 船数 × 船容量 × 班期频率
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._routes: list[RouteRequirement] = []
        self._vessel_types: list[VesselAllocationOption] = []

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="solver", type="categorical", default="pulp",
                             description="求解器: pulp, heuristic"),
            ProblemParameter(name="max_charter_ratio", type="continuous", default=0.3,
                             min_value=0.0, max_value=1.0,
                             description="最大租入比例（占总船队）"),
            ProblemParameter(name="penalty_per_teu_shortage", type="continuous", default=200.0,
                             min_value=0.0, max_value=2000.0,
                             description="缺载惩罚 ($/TEU)"),
            ProblemParameter(name="min_speed", type="continuous", default=12.0,
                             min_value=8.0, max_value=18.0,
                             description="最低航速 (节)"),
            ProblemParameter(name="max_speed", type="continuous", default=25.0,
                             min_value=15.0, max_value=30.0,
                             description="最高航速 (节)"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最小化总运营成本 = "
            "∑(自有船运营成本) + ∑(租入船租赁费) + ∑(缺载惩罚)"
        )

    def configure(
        self,
        routes: list[RouteRequirement],
        vessel_types: list[VesselAllocationOption],
    ):
        """配置航线需求和船型选项"""
        self._routes = routes
        self._vessel_types = vessel_types

    def _required_vessels(
        self,
        round_trip_nm: float,
        port_hours: float,
        speed_knots: float,
        freq_per_week: int,
    ) -> int:
        """计算维持班期频率所需船舶数"""
        sailing_hours = round_trip_nm / speed_knots
        total_hours = sailing_hours + port_hours
        cycle_days = total_hours / 24.0
        interval_days = 7.0 / freq_per_week
        return max(1, math.ceil(cycle_days / interval_days))

    def _solve_pulp(self) -> ProblemResult[dict]:
        """使用 pulp MILP 求解"""
        try:
            import pulp
        except ImportError:
            logger.warning("pulp not available, falling back to heuristic")
            return self._solve_heuristic()

        start_ts = time.time()
        num_routes = len(self._routes)
        num_types = len(self._vessel_types)

        prob = pulp.LpProblem("VesselDeployment", pulp.LpMinimize)

        # x[r][v] = 分配给航线r的v型船数量
        x = {}
        for r in range(num_routes):
            for v in range(num_types):
                x[(r, v)] = pulp.LpVariable(f"x_{r}_{v}", lowBound=0, cat="Integer")

        # charter_in[v] = 租入的v型船数量
        charter_in = [
            pulp.LpVariable(f"charter_{v}", lowBound=0, cat="Integer")
            for v in range(num_types)
        ]

        # shortage[r] = 航线r的缺载量(TEU/周)
        shortage = [
            pulp.LpVariable(f"shortage_{r}", lowBound=0)
            for r in range(num_routes)
        ]

        # 运力约束：分配的运力 + 缺载 >= 需求
        for r in range(num_routes):
            capacity_supplied = pulp.lpSum([
                x[(r, v)] * self._vessel_types[v].capacity_teu
                for v in range(num_types)
            ])
            prob += capacity_supplied + shortage[r] >= self._routes[r].min_capacity_teu

        # 自有船约束：总分配数 <= 自有可用数
        for v in range(num_types):
            prob += pulp.lpSum([x[(r, v)] for r in range(num_routes)]) <= (
                self._vessel_types[v].available_owned + charter_in[v]
            )

        # 租入约束
        max_charter_ratio = self.config.get("max_charter_ratio", 0.3)
        total_owned = sum(v.available_owned for v in self._vessel_types)
        prob += pulp.lpSum(charter_in) <= max_charter_ratio * (total_owned + pulp.lpSum(charter_in))

        # 各航线最少船舶数约束（基于班期频率）
        for r in range(num_routes):
            rt = self._routes[r]
            # 使用各船型的速度计算所需最少船数
            for v in range(num_types):
                vt = self._vessel_types[v]
                if x[(r, v)] > 0:
                    min_ships = self._required_vessels(
                        rt.round_trip_distance_nm,
                        rt.port_hours,
                        vt.design_speed_knots,
                        rt.required_frequency,
                    )
                    prob += x[(r, v)] >= min_ships * (x[(r, v)] >= 1)  # 简化：只约束正分配

        # 目标函数
        op_cost = pulp.lpSum([
            x[(r, v)] * self._vessel_types[v].op_cost_per_day * 365.0
            for r in range(num_routes)
            for v in range(num_types)
        ])
        charter_cost = pulp.lpSum([
            charter_in[v] * self._vessel_types[v].charter_in_cost_per_day * 365.0
            for v in range(num_types)
        ])
        penalty = pulp.lpSum([
            shortage[r] * self.config.get("penalty_per_teu_shortage", 200.0)
            for r in range(num_routes)
        ])

        prob += op_cost + charter_cost + penalty

        prob.solve(pulp.PULP_CBC_CMD(msg=False))

        elapsed = time.time() - start_ts
        status = pulp.LpStatus[prob.status]

        if status in ("Optimal", "Feasible"):
            allocation = []
            total_op_cost = 0.0
            total_charter_cost = 0.0

            for r in range(num_routes):
                for v in range(num_types):
                    val = pulp.value(x[(r, v)])
                    if val and val > 0.01:
                        vt = self._vessel_types[v]
                        rt = self._routes[r]
                        n_vessels = int(round(val))
                        allocation.append({
                            "route_id": rt.route_id,
                            "vessel_type": vt.type_name,
                            "num_vessels": n_vessels,
                            "capacity_teu": vt.capacity_teu * n_vessels,
                        })
                        total_op_cost += n_vessels * vt.op_cost_per_day * 365.0

            for v in range(num_types):
                val = pulp.value(charter_in[v])
                if val and val > 0.01:
                    total_charter_cost += (
                        int(round(val))
                        * self._vessel_types[v].charter_in_cost_per_day * 365.0
                    )

            total_shortage = sum(
                pulp.value(shortage[r]) or 0.0 for r in range(num_routes)
            )

            return ProblemResult[dict](
                success=True,
                objective_value=pulp.value(prob.objective),
                decision_variables={
                    "allocation": allocation,
                    "chartered_in": [
                        {"type": self._vessel_types[v].type_name,
                         "count": int(round(pulp.value(charter_in[v]) or 0))}
                        for v in range(num_types)
                        if pulp.value(charter_in[v]) and pulp.value(charter_in[v]) > 0.01
                    ],
                    "total_shortage_teu": total_shortage,
                    "total_op_cost": total_op_cost,
                    "total_charter_cost": total_charter_cost,
                },
                simulation_inputs={
                    "vessel_deployment": {
                        a["route_id"]: {
                            "vessel_type": a["vessel_type"],
                            "num_vessels": a["num_vessels"],
                            "capacity_teu": a["capacity_teu"],
                        }
                        for a in allocation
                    },
                },
                solve_time_seconds=elapsed,
                solver_status=status,
                message=(
                    f"部署 {len(allocation)} 个船-航线分配, "
                    f"缺载 {total_shortage:.0f} TEU"
                ),
            )
        else:
            return ProblemResult[dict](
                success=False,
                objective_value=0.0,
                solve_time_seconds=elapsed,
                solver_status=status,
                message=f"MILP 求解失败: {status}",
            )

    def _solve_heuristic(self) -> ProblemResult[dict]:
        """启发式分配"""
        start_ts = time.time()
        # 按优先级排航线，按成本效率排船型
        sorted_routes = sorted(self._routes, key=lambda r: (r.priority, -r.min_capacity_teu))
        sorted_vessels = sorted(
            self._vessel_types,
            key=lambda v: v.op_cost_per_day / v.capacity_teu
        )

        allocation = []
        remaining_vessels = {v.type_name: v.available_owned for v in self._vessel_types}
        total_shortage = 0.0

        for route in sorted_routes:
            needed_teu = route.min_capacity_teu
            assigned = []

            for vt in sorted_vessels:
                if remaining_vessels.get(vt.type_name, 0) <= 0:
                    continue
                if vt.capacity_teu <= 0:
                    continue

                # 计算需要多少艘
                n_vessels = max(
                    1,
                    math.ceil(needed_teu / vt.capacity_teu)
                )
                available = remaining_vessels[vt.type_name]
                n_assign = min(n_vessels, available)

                if n_assign > 0:
                    # 检查班期频率是否满足
                    req_v = self._required_vessels(
                        route.round_trip_distance_nm,
                        route.port_hours,
                        vt.design_speed_knots,
                        route.required_frequency,
                    )
                    n_assign = max(n_assign, req_v)

                    if n_assign > available:
                        n_assign = available

                    assigned.append({
                        "route_id": route.route_id,
                        "vessel_type": vt.type_name,
                        "num_vessels": n_assign,
                        "capacity_teu": vt.capacity_teu * n_assign,
                    })
                    remaining_vessels[vt.type_name] -= n_assign
                    needed_teu -= vt.capacity_teu * n_assign

            total_assigned = sum(a["capacity_teu"] for a in assigned)
            if total_assigned < route.min_capacity_teu:
                total_shortage += route.min_capacity_teu - total_assigned

            allocation.extend(assigned)

        elapsed = time.time() - start_ts
        return ProblemResult[dict](
            success=True,
            objective_value=total_shortage * self.config.get("penalty_per_teu_shortage", 200.0),
            decision_variables={
                "allocation": allocation,
                "total_shortage_teu": total_shortage,
            },
            simulation_inputs={
                "vessel_deployment": {
                    a["route_id"]: a for a in allocation
                },
            },
            solve_time_seconds=elapsed,
            solver_status="heuristic",
            message=(
                f"启发式分配 {len(allocation)} 个船-航线对, "
                f"缺载 {total_shortage:.0f} TEU"
            ),
        )

    def solve(self) -> ProblemResult[dict]:
        if not self._routes or not self._vessel_types:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置航线需求或船型选项",
            )

        solver = self.config.get("solver", "pulp")
        if solver == "pulp":
            return self._solve_pulp()
        return self._solve_heuristic()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return dict(r.simulation_inputs.get("vessel_deployment", {}))
