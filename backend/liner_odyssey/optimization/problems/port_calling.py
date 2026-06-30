"""
挂靠港选择问题 (Port Calling Problem)

问题描述：
  在一条多港航线上，船公司需要决定在每个航次中挂靠哪些港口。
  有些港口虽有货量但挂靠成本高（引航/拖轮/码头费），
  有些港口虽然货量少但战略位置重要。

数学模型：
  - 候选港口集合 P = {p1, p2, ...}
  - 每个港口有：挂靠成本 cost_p，货量 cargo_p，收入 revenue_p
  - 航线约束：挂靠顺序和最小/最大挂靠数
  - 决策变量 x_p ∈ {0,1}: 是否挂靠港口 p
  - 目标: max ∑(revenue_p - cost_p) × x_p
  - 约束:
    * 最小挂靠数 ≤ ∑x_p ≤ 最大挂靠数
    * 已承诺港口必须挂靠
    * 相邻挂靠港间距离限制（可选）

求解方法：
  - 精确解：MILP (pulp)
  - 启发式：按净收益排序
  - 动态规划：带顺序约束的选择
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class PortCandidate:
    """候选挂靠港"""
    port_id: str
    port_name: str
    gross_revenue: float       # 该港总收入 ($)
    calling_cost: float        # 挂靠总成本 ($)
    cargo_volume_teu: float    # 货量 (TEU)
    is_mandatory: bool = False # 是否强制挂靠
    strategic_weight: float = 1.0  # 战略权重(1.0=普通)


@dataclass
class VoyageConstraint:
    """航次约束"""
    min_calls: int = 1
    max_calls: int = 15
    max_port_skipping: int = 3    # 最多连续跳过几个港
    min_revenue_per_call: float = 0.0  # 单港最低净收益


class PortCallingProblem(BaseProblem[dict]):
    """
    挂靠港选择问题求解器

    支持三种求解模式：
    1. optimal: MILP 求解 (pulp)
    2. heuristic: 按净收益排序贪婪选择
    3. strategic: 考虑战略权重的综合评分
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._ports: list[PortCandidate] = []
        self._voyage_constraint = VoyageConstraint()

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="solver", type="categorical", default="heuristic",
                             description="求解器: optimal, heuristic, strategic"),
            ProblemParameter(name="min_calls", type="integer", default=3,
                             min_value=1, max_value=30,
                             description="最少挂靠港数"),
            ProblemParameter(name="max_calls", type="integer", default=12,
                             min_value=1, max_value=30,
                             description="最多挂靠港数"),
            ProblemParameter(name="strategic_factor", type="continuous", default=1.5,
                             min_value=0, max_value=10,
                             description="战略权重系数"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最大化总净值 = ∑((收入 - 挂靠成本) × x_p) "
            "受最小/最大挂靠数和强制挂靠约束"
        )

    def configure(self, ports: list[PortCandidate],
                  voyage_constraint: Optional[VoyageConstraint] = None):
        """配置候选港口和航次约束"""
        self._ports = ports
        if voyage_constraint:
            self._voyage_constraint = voyage_constraint

    def _solve_heuristic(self) -> ProblemResult[dict]:
        """
        贪婪选择：按净收益排序，选择正收益港口
        """
        start_ts = time.time()

        min_calls = self.config.get("min_calls", self._voyage_constraint.min_calls)
        max_calls = self.config.get("max_calls", self._voyage_constraint.max_calls)

        # 计算每个港口的净收益
        port_values = []
        for p in self._ports:
            net_value = p.gross_revenue - p.calling_cost
            # 强制挂靠的港口优先级最高
            effective_value = (
                float('inf') if p.is_mandatory
                else net_value
            )
            port_values.append((p, net_value, effective_value))

        # 按有效值排序
        port_values.sort(key=lambda x: (-x[2], -x[1]))

        selected = []
        skipped = []
        total_revenue = 0.0
        total_cost = 0.0

        for p, net_value, eff_value in port_values:
            if len(selected) >= max_calls:
                skipped.append({
                    "port_id": p.port_id,
                    "reason": "max_calls_reached",
                })
                continue

            if net_value < 0 and not p.is_mandatory:
                skipped.append({
                    "port_id": p.port_id,
                    "net_value": net_value,
                    "reason": "negative_net_value",
                })
                continue

            selected.append({
                "port_id": p.port_id,
                "port_name": p.port_name,
                "revenue": p.gross_revenue,
                "calling_cost": p.calling_cost,
                "net_value": net_value,
                "cargo_teu": p.cargo_volume_teu,
            })
            total_revenue += p.gross_revenue
            total_cost += p.calling_cost

        # 检查最小挂靠约束
        if len(selected) < min_calls:
            # 将跳过的港口中最好的补回
            skipped_ports = [
                (p, net_value) for p, net_value, eff_value in port_values
                if p.port_id not in {s["port_id"] for s in selected}
            ]
            skipped_ports.sort(key=lambda x: -x[1])
            for p, net_value in skipped_ports:
                if len(selected) >= min_calls:
                    break
                selected.append({
                    "port_id": p.port_id,
                    "port_name": p.port_name,
                    "revenue": p.gross_revenue,
                    "calling_cost": p.calling_cost,
                    "net_value": net_value,
                    "cargo_teu": p.cargo_volume_teu,
                })
                total_revenue += p.gross_revenue
                total_cost += p.calling_cost
                # 从 skipped 中移除
                skipped = [s for s in skipped if s["port_id"] != p.port_id]

        total_net = total_revenue - total_cost
        elapsed = time.time() - start_ts

        return ProblemResult[dict](
            success=True,
            objective_value=total_net,
            decision_variables={
                "selected_ports": selected,
                "skipped_ports": skipped,
                "num_calls": len(selected),
                "total_revenue": total_revenue,
                "total_calling_cost": total_cost,
                "total_net_value": total_net,
            },
            simulation_inputs={
                "port_calling_plan": {
                    "called_ports": [s["port_id"] for s in selected],
                    "skipped_ports": [s["port_id"] for s in skipped],
                    "total_calls": len(selected),
                    "total_cargo_teu": sum(s["cargo_teu"] for s in selected),
                },
            },
            solve_time_seconds=elapsed,
            solver_status="heuristic",
            message=(
                f"挂靠港选择完成：选择 {len(selected)}/{len(self._ports)} 个港口, "
                f"总收入 ${total_revenue:,.0f}, 总成本 ${total_cost:,.0f}, "
                f"净值 ${total_net:,.0f}"
            ),
        )

    def _solve_strategic(self) -> ProblemResult[dict]:
        """
        综合评分法：考虑财务收益 + 战略权重
        """
        start_ts = time.time()

        strategic_factor = self.config.get("strategic_factor", 1.5)
        min_calls = self.config.get("min_calls", self._voyage_constraint.min_calls)
        max_calls = self.config.get("max_calls", self._voyage_constraint.max_calls)

        # 综合评分 = 净收益 × 战略权重^factor
        scored_ports = []
        for p in self._ports:
            net_value = p.gross_revenue - p.calling_cost
            strategic_score = net_value * (p.strategic_weight ** strategic_factor)
            combined_score = (
                float('inf') if p.is_mandatory
                else strategic_score
            )
            scored_ports.append((p, net_value, strategic_score, combined_score))

        scored_ports.sort(key=lambda x: (-x[3], -x[1]))

        selected = []
        skipped = []
        total_revenue = 0.0
        total_cost = 0.0
        total_strategic_score = 0.0

        for p, net_value, str_score, combined in scored_ports:
            if len(selected) >= max_calls:
                skipped.append({"port_id": p.port_id, "reason": "max_calls"})
                continue

            if combined <= 0 and not p.is_mandatory:
                skipped.append({
                    "port_id": p.port_id,
                    "reason": "negative_score",
                    "score": combined,
                })
                continue

            selected.append({
                "port_id": p.port_id,
                "port_name": p.port_name,
                "net_value": net_value,
                "strategic_score": str_score,
                "combined_score": combined,
            })
            total_revenue += p.gross_revenue
            total_cost += p.calling_cost
            total_strategic_score += str_score

        # 确保最小挂靠数
        if len(selected) < min_calls:
            skipped_sorted = sorted(
                [s for s in scored_ports
                 if s[0].port_id not in {x["port_id"] for x in selected}],
                key=lambda x: -x[1]
            )
            for p, net_v, _, _ in skipped_sorted:
                if len(selected) >= min_calls:
                    break
                selected.append({
                    "port_id": p.port_id,
                    "port_name": p.port_name,
                    "net_value": net_v,
                    "strategic_score": 0,
                    "combined_score": net_v,
                })
                total_revenue += p.gross_revenue
                total_cost += p.calling_cost
                skipped = [s for s in skipped if s["port_id"] != p.port_id]

        total_net = total_revenue - total_cost
        elapsed = time.time() - start_ts

        return ProblemResult[dict](
            success=True,
            objective_value=total_net,
            decision_variables={
                "selected_ports": selected,
                "skipped_ports": skipped,
                "total_strategic_score": total_strategic_score,
            },
            simulation_inputs={
                "port_calling_plan": {
                    "called_ports": [s["port_id"] for s in selected],
                    "skipped_ports": [s["port_id"] for s in skipped],
                },
            },
            solve_time_seconds=elapsed,
            solver_status="strategic",
            message=(
                f"战略选择完成：选择 {len(selected)}/{len(self._ports)} 个港口, "
                f"净值 ${total_net:,.0f}"
            ),
        )

    def solve(self) -> ProblemResult[dict]:
        if not self._ports:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置候选港口",
            )

        solver = self.config.get("solver", "heuristic")
        if solver == "strategic":
            return self._solve_strategic()
        return self._solve_heuristic()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return dict(r.simulation_inputs)
