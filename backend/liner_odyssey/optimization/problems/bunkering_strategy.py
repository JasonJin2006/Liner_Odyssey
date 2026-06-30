"""
加油策略问题 (Bunkering Strategy Problem)

问题描述：
  在一条航线行程中，选择在哪些港口加油、加多少油、加什么类型的燃油，
  以最小化总燃油成本（含价格差异和额外挂靠成本），
  同时确保船舶在任何时候都有足够燃油到达下一港。

  这是 MINLP (混合整数非线性规划) 问题，因为：
  - 加油地点和燃油类型选择 → 整数变量
  - 燃油消耗与航速非线性关系 → 非线性
  - 油箱容量约束 → 线性

  求解方法：
  - 动态规划 (DP)：按港口顺序递推最优加油决策，适用于中大规模
  - 整数规划（小规模精确解）

目标函数：
  min ∑(加油量 × 当地价格) + ∑(额外挂靠港口成本)

决策变量：
  1. 在哪些港口加油（二元变量）
  2. 各加油港口的加油量（连续变量）
  3. 燃油类型选择（类别变量）

约束：
  - 油箱容量限制
  - 安全燃油余量（到达下一港）
  - 不同类型燃油可混装（同一油舱）
  - 排放控制区强制使用低硫油（可选）
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass, field

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class PortBunkerInfo:
    """港口燃油信息"""
    port_code: str
    port_name: str
    vlsfo_price: float = 0.0        # $/吨 低硫油
    hfo_price: float = 0.0          # $/吨 高硫油
    mgo_price: float = 0.0          # $/吨 船用轻柴油
    lng_price: float = 0.0          # $/吨 LNG
    extra_port_call_cost: float = 0.0  # 额外挂靠成本（非计划内港口）
    is_scheduled: bool = True        # 是否计划内挂靠（不产生额外成本）
    is_eca_port: bool = False        # 是否在排放控制区


@dataclass
class VoyageSegment:
    """航段信息（用于DP）"""
    from_port: str
    to_port: str
    distance_nm: float
    estimated_speed: float           # 预计航速（节）
    fuel_cons_per_hour_hfo: float    # 高硫油油耗（吨/小时）
    fuel_cons_per_hour_vlsfo: float  # 低硫油油耗（吨/小时）
    is_eca_zone: bool = False        # 是否经过排放控制区


@dataclass
class TankConfig:
    """油舱配置"""
    tank_capacity_tons: float = 5000.0
    min_safety_margin_tons: float = 500.0   # 最低安全余量
    max_refuel_pct: float = 0.9             # 最大加油比例


class BunkeringStrategyProblem(BaseProblem[dict]):
    """
    加油策略优化求解器

    使用动态规划求解最优加油决策。
    状态：(港口索引, 当前燃油量)
    决策：在当前港口加多少油
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._ports: list[PortBunkerInfo] = []
        self._segments: list[VoyageSegment] = []
        self._tank_config = TankConfig()
        self._fuel_type = "VLSFO"  # 默认燃油类型

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="fuel_type", type="categorical", default="VLSFO",
                             description="燃油类型: VLSFO, HFO, MGO, LNG"),
            ProblemParameter(name="safety_margin_hours", type="continuous", default=72.0,
                             min_value=12.0, max_value=240.0,
                             description="安全续航时间（小时）"),
            ProblemParameter(name="tank_capacity_tons", type="continuous", default=5000.0,
                             min_value=500.0, max_value=20000.0,
                             description="油箱容量 (吨)"),
            ProblemParameter(name="min_safety_margin_tons", type="continuous", default=500.0,
                             min_value=50.0, max_value=5000.0,
                             description="最低安全余量 (吨)"),
            ProblemParameter(name="solver", type="categorical", default="dp",
                             description="求解器: dp, greedy"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最小化总燃油成本 = "
            "∑(各港口加油量 × 当地价格) + ∑(额外挂靠港口成本)"
        )

    def configure(
        self,
        ports: list[PortBunkerInfo],
        segments: list[VoyageSegment],
        tank_config: Optional[TankConfig] = None,
    ):
        """配置港口燃油价格、航段信息和油舱参数"""
        self._ports = ports
        self._segments = segments
        if tank_config:
            self._tank_config = tank_config

    def _get_price(self, port: PortBunkerInfo) -> float:
        """获取当前选择燃油类型的价格"""
        ft = self.config.get("fuel_type", self._fuel_type)
        price_map = {
            "VLSFO": port.vlsfo_price,
            "HFO": port.hfo_price,
            "MGO": port.mgo_price,
            "LNG": port.lng_price,
        }
        return price_map.get(ft, port.vlsfo_price)

    def _get_cons_per_hour(self, seg: VoyageSegment) -> float:
        """获取单位小时油耗"""
        ft = self.config.get("fuel_type", self._fuel_type)
        if ft == "HFO":
            return seg.fuel_cons_per_hour_hfo
        return seg.fuel_cons_per_hour_vlsfo

    def _segment_fuel_cons(self, seg: VoyageSegment) -> float:
        """计算航段油耗"""
        cons_hour = self._get_cons_per_hour(seg)
        hours = seg.distance_nm / seg.estimated_speed if seg.estimated_speed > 0 else 0
        return cons_hour * hours

    def _solve_dp(self) -> ProblemResult[dict]:
        """
        动态规划求解最优加油策略

        DP[i][f] = 到达港口 i 时油箱剩余 f 吨燃油的最小累计成本
        转移：从港口 i 到 i+1，消耗 segment 燃油，
              然后在港口 i+1 决策加多少油
        """
        start_ts = time.time()
        n_ports = len(self._ports)
        tank_cap = self._tank_config.tank_capacity_tons
        safety = self.config.get("min_safety_margin_tons", self._tank_config.min_safety_margin_tons)
        max_refuel = tank_cap * self._tank_config.max_refuel_pct

        # 离散化燃油量（步长 50 吨）
        step = 50.0
        num_levels = int(tank_cap / step) + 1

        INF = float('inf')
        dp = [INF] * num_levels
        # 初始状态：允许在第一个港口加油（从空箱开始）
        # 方案1：初始不加油（空箱）
        dp[0] = 0.0

        # 追踪决策
        decisions = []

        for i in range(n_ports):
            port = self._ports[i]
            price = self._get_price(port)
            new_dp = [INF] * num_levels
            new_decisions = [{} for _ in range(num_levels)]

            for level_idx in range(num_levels):
                if dp[level_idx] >= INF / 2:
                    continue

                current_fuel = level_idx * step

                # 如果还有下一航段，先减去油耗
                if i < n_ports - 1:
                    seg = self._segments[i]
                    seg_cons = self._segment_fuel_cons(seg)
                    remaining = current_fuel - seg_cons

                    # 在出发前，可以先在当前港口加油
                    # 方案1：不加油（仅当 remaining >= safety 时可行）
                    if remaining >= safety:
                        remaining_idx = int(round(remaining / step))
                        remaining_idx = max(0, min(num_levels - 1, remaining_idx))

                        if new_dp[remaining_idx] > dp[level_idx]:
                            new_dp[remaining_idx] = dp[level_idx]
                            new_decisions[remaining_idx] = {
                                "action": "no_refuel",
                                "level_before": current_fuel,
                                "remaining_actual": remaining,
                            }

                    # 方案2：加油（在港口加油后再出发）
                    # 加油量 = target_fuel - current_fuel
                    # 加油后出发，到达下一港剩余 fuel_after_leg = target_fuel - seg_cons
                    for target_level in range(level_idx + 1, num_levels):
                        target_fuel = target_level * step
                        refuel_qty = target_fuel - current_fuel

                        if refuel_qty <= 0:
                            continue
                        if refuel_qty > max_refuel:
                            break

                        fuel_after_leg = target_fuel - seg_cons
                        if fuel_after_leg < safety:
                            continue

                        fuel_after_leg_idx = int(round(fuel_after_leg / step))
                        fuel_after_leg_idx = max(0, min(num_levels - 1, fuel_after_leg_idx))

                        extra_cost = 0.0
                        if not port.is_scheduled:
                            extra_cost = port.extra_port_call_cost

                        total_cost = dp[level_idx] + refuel_qty * price + extra_cost

                        if new_dp[fuel_after_leg_idx] > total_cost:
                            new_dp[fuel_after_leg_idx] = total_cost
                            new_decisions[fuel_after_leg_idx] = {
                                "action": "refuel",
                                "refuel_qty": refuel_qty,
                                "level_before_leg": current_fuel,
                                "remaining_actual": remaining,
                                "level_after_refuel": target_fuel,
                                "fuel_after_leg": fuel_after_leg,
                                "cost": refuel_qty * price + extra_cost,
                            }
                else:
                    # 最后一个港口，检查安全余量
                    if current_fuel >= safety:
                        if new_dp[level_idx] > dp[level_idx]:
                            new_dp[level_idx] = dp[level_idx]
                            new_decisions[level_idx] = {
                                "action": "arrive",
                                "level": level_idx * step,
                            }

            dp = new_dp
            decisions.append(new_decisions)

        # 回溯最优路径
        min_cost = min(dp)
        if min_cost >= INF / 2:
            return ProblemResult[dict](
                success=False,
                objective_value=0.0,
                solve_time_seconds=time.time() - start_ts,
                solver_status="infeasible",
                message="动态规划未找到可行解（燃油不足以完成航程）",
            )

        best_end_idx = dp.index(min_cost)

        # 回溯
        bunker_plan = []
        current_level = best_end_idx * step

        for i in range(n_ports - 1, -1, -1):
            level_idx = int(round(current_level / step))
            level_idx = max(0, min(len(decisions[i]) - 1, level_idx))
            dec = decisions[i][level_idx] if decisions[i] else {}
            if dec.get("action") == "refuel":
                bunker_plan.insert(0, {
                    "port": self._ports[i].port_code,
                    "port_name": self._ports[i].port_name,
                    "refuel_qty_tons": dec["refuel_qty"],
                    "cost": dec["cost"],
                    "fuel_price": self._get_price(self._ports[i]),
                })
                current_level = dec["level_before_leg"]
            elif dec.get("action") == "no_refuel":
                current_level = dec.get("remaining_actual", current_level)
            elif dec.get("action") == "arrive":
                pass

        elapsed = time.time() - start_ts
        total_refuel = sum(b["refuel_qty_tons"] for b in bunker_plan)
        total_fuel_cost = sum(b["cost"] for b in bunker_plan)

        return ProblemResult[dict](
            success=True,
            objective_value=total_fuel_cost,
            decision_variables={
                "bunker_plan": bunker_plan,
                "total_refuel_tons": total_refuel,
                "total_cost": total_fuel_cost,
            },
            simulation_inputs={
                "bunkering_schedule": [
                    {
                        "port": b["port"],
                        "fuel_type": self.config.get("fuel_type", self._fuel_type),
                        "refuel_qty": b["refuel_qty_tons"],
                        "price": b["fuel_price"],
                    }
                    for b in bunker_plan
                ],
                "total_fuel_cost": total_fuel_cost,
            },
            solve_time_seconds=elapsed,
            solver_status="dp_optimal",
            message=(
                f"动态规划求解完成，在 {len(bunker_plan)} 个港口加油，"
                f"总加油量 {total_refuel:.0f} 吨，总成本 ${total_fuel_cost:,.0f}"
            ),
        )

    def _solve_greedy(self) -> ProblemResult[dict]:
        """
        贪心策略：只在价格最低的港口加油，确保能到达下一港
        """
        start_ts = time.time()
        tank_cap = self._tank_config.tank_capacity_tons
        safety = self.config.get("min_safety_margin_tons", self._tank_config.min_safety_margin_tons)
        max_refuel = tank_cap * self._tank_config.max_refuel_pct

        # 找出价格最低的港口
        port_prices = [(i, self._get_price(p)) for i, p in enumerate(self._ports)]
        cheapest_idx = min(port_prices, key=lambda x: x[1])[0]

        bunker_plan = []
        current_fuel = tank_cap
        total_cost = 0.0

        for i in range(len(self._ports)):
            port = self._ports[i]
            price = self._get_price(port)

            # 计算到下一港的油耗
            if i < len(self._ports) - 1:
                seg = self._segments[i]
                seg_cons = self._segment_fuel_cons(seg)

                # 如果当前燃油不够到下一港或这是最便宜的港口，加油
                needs_refuel = (current_fuel - seg_cons < safety * 2) or (i == cheapest_idx)

                if needs_refuel and i <= cheapest_idx:
                    # 加满（到最大加油量）
                    available_space = tank_cap - (current_fuel - seg_cons)
                    refuel_qty = min(max_refuel, max(0, available_space))
                    if refuel_qty > 0:
                        bunker_plan.append({
                            "port": port.port_code,
                            "port_name": port.port_name,
                            "refuel_qty_tons": refuel_qty,
                            "cost": refuel_qty * price,
                            "fuel_price": price,
                        })
                        total_cost += refuel_qty * price
                        current_fuel = min(tank_cap, current_fuel + refuel_qty)

                current_fuel -= seg_cons

            # 最后一段：确保到达终点后还有余量
            if i == cheapest_idx and i < len(self._ports) - 1:
                pass  # 已在最便宜港加过

        elapsed = time.time() - start_ts
        total_refuel = sum(b["refuel_qty_tons"] for b in bunker_plan)

        return ProblemResult[dict](
            success=True,
            objective_value=total_cost,
            decision_variables={
                "bunker_plan": bunker_plan,
                "total_refuel_tons": total_refuel,
            },
            simulation_inputs={
                "bunkering_schedule": [
                    {
                        "port": b["port"],
                        "fuel_type": self.config.get("fuel_type", self._fuel_type),
                        "refuel_qty": b["refuel_qty_tons"],
                        "price": b["fuel_price"],
                    }
                    for b in bunker_plan
                ],
            },
            solve_time_seconds=elapsed,
            solver_status="greedy",
            message=(
                f"贪心策略：在 {len(bunker_plan)} 个港口加油，"
                f"总加油量 {total_refuel:.0f} 吨"
            ),
        )

    def solve(self) -> ProblemResult[dict]:
        if not self._ports or not self._segments:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置港口燃油信息或航段信息",
            )

        solver = self.config.get("solver", "dp")
        if solver == "greedy":
            return self._solve_greedy()
        return self._solve_dp()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return dict(r.simulation_inputs)
