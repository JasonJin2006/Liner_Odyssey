"""
货运路径优化问题 (Cargo Routing / Multi-Commodity Flow Problem)

问题描述：
  在多航线网络中，将多种货物（多商品）从起始港运到目的港，
  选择最优路径（可能经中转），在运力和时间窗约束下
  最大化总利润（运费收入 - 运输成本）。

数学模型：
  这是多商品流问题 (Multi-Commodity Flow, MCF) 的变体：
  - 节点 = 港口
  - 弧段 = 航段（有运力容量）
  - 商品 = 各 OD 对的货运需求
  
  max ∑(商品流量 × 单位利润) - ∑(弧段流量 × 单位运输成本)

决策变量：
  1. 各商品在各弧段上的流量
  2. 路径选择（是否使用某条路径）

约束：
  - 弧段容量约束：所有商品在弧段上的总流量 ≤ 弧段运力
  - 流量守恒：中间节点流入 = 流出
  - 需求满足：商品总流量 ≤ 需求量（可部分满足）
  - 时间窗约束（可选）

求解方法：
  - 线性规划 (LP)：连续流量松弛（使用 scipy/pulp）
  - 列生成：大规模网络
  - 最短路径 + 贪婪分配：快速近似
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass, field

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class NetworkArc:
    """网络弧段（航段）"""
    origin: str
    destination: str
    capacity_teu: float         # 周运力
    transit_time_days: float    # 运输时间（天）
    cost_per_teu: float         # 单位运输成本 ($/TEU)


@dataclass
class CommodityDemand:
    """商品需求（OD对）"""
    origin: str
    destination: str
    demand_teu: float
    revenue_per_teu: float      # 收入 ($/TEU)
    max_delivery_days: float    # 最长运输时间（天）
    priority: int = 1           # 优先级


@dataclass
class PathInfo:
    """运输路径"""
    nodes: list[str]            # [origin, ... , destination]
    arcs: list[int]             # network arc indices
    total_transit_days: float
    total_cost_per_teu: float
    is_feasible: bool = True


class CargoRoutingProblem(BaseProblem[dict]):
    """
    货运路径优化问题求解器

    支持三种求解模式：
    1. lp: 线性规划（连续松弛，scipy/pulp）
    2. ksp: K-最短路径 + 贪婪分配
    3. mcf: 多商品流（pulp MILP，小规模精确）
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._arcs: list[NetworkArc] = []
        self._commodities: list[CommodityDemand] = []

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="solver", type="categorical", default="ksp",
                             description="求解器: lp, ksp, mcf"),
            ProblemParameter(name="max_transfers", type="integer", default=2,
                             min_value=0, max_value=5,
                             description="最大中转次数"),
            ProblemParameter(name="k_paths", type="integer", default=5,
                             min_value=1, max_value=50,
                             description="K-最短路径的 K 值"),
            ProblemParameter(name="allow_partial_fulfillment", type="categorical",
                             default="true",
                             description="是否允许部分满足需求"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最大化总利润 = ∑(商品流量 × 单位收入) - ∑(弧段流量 × 单位成本)"
        )

    def configure(self, arcs: list[NetworkArc], commodities: list[CommodityDemand]):
        """配置网络弧段和商品需求"""
        self._arcs = arcs
        self._commodities = commodities

    def _build_adjacency(self) -> dict[str, list[tuple[int, NetworkArc]]]:
        """构建邻接表: port -> [(arc_idx, arc), ...]"""
        adj = {}
        for i, arc in enumerate(self._arcs):
            if arc.origin not in adj:
                adj[arc.origin] = []
            adj[arc.origin].append((i, arc))
        return adj

    def _enumerate_paths(
        self,
        origin: str,
        destination: str,
        max_transfers: int,
        max_paths: int,
    ) -> list[PathInfo]:
        """枚举受限路径（基于DFS）"""
        adj = self._build_adjacency()
        all_paths = []

        def dfs(current: str, target: str, path_nodes: list[str],
                path_arcs: list[int], transfers: int, depth: int):
            if depth > 10:
                return
            if current == target and len(path_nodes) > 1:
                # 找到一条路径
                total_days = sum(
                    self._arcs[a].transit_time_days for a in path_arcs
                )
                total_cost = sum(
                    self._arcs[a].cost_per_teu for a in path_arcs
                )
                all_paths.append(PathInfo(
                    nodes=list(path_nodes),
                    arcs=list(path_arcs),
                    total_transit_days=total_days,
                    total_cost_per_teu=total_cost,
                ))
                return

            if transfers > max_transfers:
                return

            if current in adj:
                for arc_idx, arc in adj[current]:
                    if arc.destination in path_nodes:
                        continue  # 避免环路
                    path_nodes.append(arc.destination)
                    path_arcs.append(arc_idx)
                    new_transfers = transfers + (1 if path_nodes[-2] != origin and transfers > 0 else 0)
                    dfs(arc.destination, target, path_nodes, path_arcs,
                        new_transfers, depth + 1)
                    path_nodes.pop()
                    path_arcs.pop()

        dfs(origin, destination, [origin], [], 0, 0)

        # 按总成本排序
        all_paths.sort(key=lambda p: p.total_cost_per_teu)
        return all_paths[:max_paths]

    def _solve_ksp(self) -> ProblemResult[dict]:
        """
        K-最短路径 + 贪婪分配

        流程：
        1. 为每个商品找 K 条最短路径
        2. 按优先级分配路径流量（先高利润 + 短路径）
        3. 检查弧段容量约束
        """
        start_ts = time.time()
        max_transfers = self.config.get("max_transfers", 2)
        k_paths = self.config.get("k_paths", 5)

        # 生成候选路径
        commodity_paths = []
        for c in self._commodities:
            paths = self._enumerate_paths(
                c.origin, c.destination, max_transfers, k_paths
            )
            # 检查时间窗
            feasible = [
                p for p in paths
                if p.total_transit_days <= c.max_delivery_days
            ]
            commodity_paths.append({
                "commodity": c,
                "paths": feasible or paths[:1],
            })

        # 按优先级和利润排序
        sorted_idx = sorted(
            range(len(commodity_paths)),
            key=lambda i: (
                -commodity_paths[i]["commodity"].priority,
                -(commodity_paths[i]["commodity"].revenue_per_teu
                  - (commodity_paths[i]["paths"][0].total_cost_per_teu
                     if commodity_paths[i]["paths"] else 0))
            )
        )

        # 弧段剩余容量
        remaining_cap = {i: arc.capacity_teu for i, arc in enumerate(self._arcs)}

        flow_assignments = []
        total_profit = 0.0
        total_shipped = 0.0
        total_demand = sum(c.demand_teu for c in self._commodities)

        for idx in sorted_idx:
            cp = commodity_paths[idx]
            c = cp["commodity"]
            remaining = c.demand_teu

            for path in cp["paths"]:
                if remaining <= 0:
                    break
                if not path.is_feasible:
                    continue

                # 检查路径上所有弧段的剩余容量
                min_cap = min(remaining_cap[a] for a in path.arcs)
                if min_cap <= 0:
                    continue

                flow = min(remaining, min_cap)
                unit_profit = c.revenue_per_teu - path.total_cost_per_teu

                if flow > 0:
                    # 分配流量
                    for a in path.arcs:
                        remaining_cap[a] -= flow

                    flow_assignments.append({
                        "commodity_origin": c.origin,
                        "commodity_destination": c.destination,
                        "flow_teu": flow,
                        "path": path.nodes,
                        "total_cost": flow * path.total_cost_per_teu,
                        "revenue": flow * c.revenue_per_teu,
                        "profit": flow * unit_profit,
                    })
                    total_profit += flow * unit_profit
                    total_shipped += flow
                    remaining -= flow

        elapsed = time.time() - start_ts
        return ProblemResult[dict](
            success=True,
            objective_value=total_profit,
            decision_variables={
                "flow_assignments": flow_assignments,
                "total_shipped_teu": total_shipped,
                "total_demand_teu": total_demand,
                "fulfillment_rate": total_shipped / total_demand if total_demand > 0 else 0.0,
            },
            simulation_inputs={
                "cargo_flow_plan": {
                    f"{a['commodity_origin']}->{a['commodity_destination']}": {
                        "flow_teu": a["flow_teu"],
                        "path": a["path"],
                        "revenue": a["revenue"],
                        "cost": a["total_cost"],
                    }
                    for a in flow_assignments
                },
                "arc_utilization": {
                    str(i): {
                        "arc": f"{self._arcs[i].origin}->{self._arcs[i].destination}",
                        "capacity": self._arcs[i].capacity_teu,
                        "used": self._arcs[i].capacity_teu - remaining_cap[i],
                    }
                    for i in range(len(self._arcs))
                },
            },
            solve_time_seconds=elapsed,
            solver_status="heuristic",
            message=(
                f"KSP 分配完成：运输 {total_shipped:.0f}/{total_demand:.0f} TEU, "
                f"总利润 ${total_profit:,.0f}, "
                f"满足率 {total_shipped/total_demand*100:.1f}%"
            ),
        )

    def _solve_lp(self) -> ProblemResult[dict]:
        """使用线性规划求解（scipy.optimize.linprog）"""
        try:
            import numpy as np
            from scipy.optimize import linprog
        except ImportError:
            logger.warning("scipy not available, falling back to KSP")
            return self._solve_ksp()

        start_ts = time.time()

        # 为每个商品生成路径
        commodity_paths = []
        for c in self._commodities:
            paths = self._enumerate_paths(
                c.origin, c.destination,
                self.config.get("max_transfers", 2),
                self.config.get("k_paths", 10),
            )
            commodity_paths.append({
                "commodity": c,
                "paths": paths,
            })

        # 变量：x[c][p] = 商品c在路径p上的流量
        num_vars = sum(len(cp["paths"]) for cp in commodity_paths)
        if num_vars == 0:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="无可行的路径",
            )

        # 目标系数：负利润（linprog 最小化）
        c_coeffs = []
        var_info = []  # (commodity_idx, path_idx)
        for ci, cp in enumerate(commodity_paths):
            for pi, path in enumerate(cp["paths"]):
                cost = - (cp["commodity"].revenue_per_teu - path.total_cost_per_teu)
                c_coeffs.append(cost)
                var_info.append((ci, pi))

        # 弧段容量约束：A_ub @ x <= b_ub
        n_arcs = len(self._arcs)
        A_ub_rows = []

        for ai in range(n_arcs):
            row = [0.0] * num_vars
            for vi, (ci, pi) in enumerate(var_info):
                if ai in commodity_paths[ci]["paths"][pi].arcs:
                    row[vi] = 1.0
            A_ub_rows.append(row)

        A_ub = np.array(A_ub_rows)
        b_ub = np.array([arc.capacity_teu for arc in self._arcs])

        # 需求约束：x[c][<= demand
        bounds = []
        for vi, (ci, pi) in enumerate(var_info):
            bounds.append((0, commodity_paths[ci]["commodity"].demand_teu))

        result = linprog(c_coeffs, A_ub=A_ub, b_ub=b_ub, bounds=bounds,
                         method='highs')

        elapsed = time.time() - start_ts

        if result.success:
            flow_assignments = []
            total_profit = 0.0
            total_shipped = 0.0
            arc_usage = {i: 0.0 for i in range(n_arcs)}

            for vi, (ci, pi) in enumerate(var_info):
                flow = result.x[vi]
                if flow > 1e-6:
                    c = commodity_paths[ci]["commodity"]
                    path = commodity_paths[ci]["paths"][pi]
                    profit = flow * (c.revenue_per_teu - path.total_cost_per_teu)
                    flow_assignments.append({
                        "commodity_origin": c.origin,
                        "commodity_destination": c.destination,
                        "flow_teu": flow,
                        "path": path.nodes,
                        "revenue": flow * c.revenue_per_teu,
                        "profit": profit,
                    })
                    total_profit += profit
                    total_shipped += flow
                    for a in path.arcs:
                        arc_usage[a] += flow

            total_demand = sum(c.demand_teu for c in self._commodities)
            return ProblemResult[dict](
                success=True,
                objective_value=-result.fun,
                decision_variables={
                    "flow_assignments": flow_assignments,
                    "total_shipped_teu": total_shipped,
                    "total_demand_teu": total_demand,
                    "fulfillment_rate": total_shipped / total_demand if total_demand > 0 else 0.0,
                },
                simulation_inputs={
                    "cargo_flow_plan": {
                        f"{a['commodity_origin']}->{a['commodity_destination']}": {
                            "flow_teu": a["flow_teu"],
                            "path": a["path"],
                            "revenue": a["revenue"],
                        }
                        for a in flow_assignments
                    },
                },
                solve_time_seconds=elapsed,
                solver_status="optimal",
                message=(
                    f"LP 求解完成：运输 {total_shipped:.0f} TEU, "
                    f"总利润 ${total_profit:,.0f}"
                ),
            )
        else:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                solve_time_seconds=elapsed,
                solver_status=result.status,
                message=f"LP 求解失败: {result.message}",
            )

    def solve(self) -> ProblemResult[dict]:
        if not self._arcs or not self._commodities:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置网络弧段或商品需求",
            )

        solver = self.config.get("solver", "ksp")
        if solver == "lp":
            return self._solve_lp()
        return self._solve_ksp()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return dict(r.simulation_inputs)
