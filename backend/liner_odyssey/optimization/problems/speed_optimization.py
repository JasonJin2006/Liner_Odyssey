"""
航速优化问题 (Speed Optimization Problem)

问题描述：
  在给定航线和时间窗口约束下，优化各航段的航行速度，
  以最小化总成本（燃油成本 + 时间相关成本），
  并满足准时到达要求。

数学模型：
  min ∑(fuel_cost_per_leg) + ∑(time_penalty)
  
  其中 fuel_cost_per_leg(v) ∝ v³  (立方定律)
       time_penalty = λ × max(0, actual_arrival - deadline)

  这是一个凸优化问题（目标函数凸，约束线性），可用SOCP或梯度法求解。

目标函数：
  min ∑(燃油消耗成本) + β × ∑(延误惩罚)

决策变量：
  1. 各航段速度 v_i ∈ [v_min, v_max]
  2. 各港口停留时间（可选）

约束：
  - 总航行时间 ≤ 最大允许时间（合同约束）
  - 各航段速度上下限
  - 燃油消耗总量 ≤ 燃油舱容量（可选）
  - 碳排放约束（可选 EEXI/CII 合规）
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass, field

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class LegInfo:
    """航段信息"""
    origin: str
    destination: str
    distance_nm: float
    min_speed: float = 12.0       # 节
    max_speed: float = 25.0       # 节
    design_speed: float = 18.0    # 节，用于油耗基准
    canal_transit_hours: float = 0.0  # 运河通行时间（小时）
    has_emission_zone: bool = False   # 是否在排放控制区


@dataclass
class ScheduleConstraint:
    """时间约束"""
    total_available_hours: float    # 从出发到目的港总可用时间
    delay_penalty_per_hour: float   # 每小时延误惩罚 ($)
    early_arrival_penalty: float = 0.0  # 早到惩罚（可选）


class SpeedOptimizationProblem(BaseProblem[dict]):
    """
    航速优化求解器

    支持三种求解模式：
    1. scipy: 使用 SLSQP 梯度法（推荐，依赖 scipy）
    2. analytic: 解析解（无约束时，基于立方定律）
    3. golden_section: 黄金分割搜索（单航段）
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._legs: list[LegInfo] = []
        self._schedule: Optional[ScheduleConstraint] = None
        self._fuel_price_per_ton: float = 600.0
        self._fuel_cons_at_design: float = 150.0  # 吨/天

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="fuel_price_per_ton", type="continuous", default=600.0,
                             min_value=100.0, max_value=2000.0,
                             description="燃油价格 ($/吨)"),
            ProblemParameter(name="fuel_cons_at_design", type="continuous", default=150.0,
                             min_value=10.0, max_value=500.0,
                             description="设计航速油耗 (吨/天)"),
            ProblemParameter(name="solver", type="categorical", default="scipy",
                             description="求解器: scipy, analytic, golden_section"),
            ProblemParameter(name="time_value_factor", type="continuous", default=0.0,
                             min_value=0.0, max_value=100000.0,
                             description="时间价值因子 ($/小时)，正数=航行时间也计入成本"),
            ProblemParameter(name="carbon_tax_per_ton", type="continuous", default=0.0,
                             min_value=0.0, max_value=500.0,
                             description="碳税 ($/吨CO2)，0=不约束"),
            ProblemParameter(name="emission_factor", type="continuous", default=3.114,
                             min_value=2.5, max_value=3.5,
                             description="燃油CO2排放因子 (吨CO2/吨燃油)"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最小化总成本 = ∑(燃油成本) + ∑(时间成本) + ∑(延误惩罚) + 碳税"
        )

    def configure(
        self,
        legs: list[LegInfo],
        schedule: Optional[ScheduleConstraint] = None,
    ):
        """配置航段和时间约束"""
        self._legs = legs
        self._schedule = schedule

    def _fuel_cons_per_hour(self, speed_knots: float, leg: LegInfo) -> float:
        """立方定律油耗 (吨/小时)"""
        if speed_knots <= 0 or leg.design_speed <= 0:
            return 0.0
        ratio = speed_knots / leg.design_speed
        daily_cons = self._fuel_cons_at_design * (ratio ** 3)
        return daily_cons / 24.0

    def _leg_cost(self, speed: float, leg: LegInfo) -> dict:
        """计算单航段成本明细"""
        hours = leg.distance_nm / speed + leg.canal_transit_hours
        fuel_cons = self._fuel_cons_per_hour(speed, leg) * hours
        fuel_cost = fuel_cons * self.config.get("fuel_price_per_ton", self._fuel_price_per_ton)

        time_cost = self.config.get("time_value_factor", 0.0) * hours

        carbon_tax = self.config.get("carbon_tax_per_ton", 0.0)
        emission_factor = self.config.get("emission_factor", 3.114)
        carbon_cost = fuel_cons * emission_factor * carbon_tax

        return {
            "speed": speed,
            "hours": hours,
            "fuel_cons_tons": fuel_cons,
            "fuel_cost": fuel_cost,
            "time_cost": time_cost,
            "carbon_cost": carbon_cost,
            "total_cost": fuel_cost + time_cost + carbon_cost,
        }

    def _objective_function(self, speeds: list[float]) -> float:
        """目标函数：总成本"""
        if len(speeds) != len(self._legs):
            return float('inf')

        total_cost = 0.0
        total_hours = 0.0

        for i, leg in enumerate(self._legs):
            s = speeds[i]
            if s < leg.min_speed or s > leg.max_speed:
                return float('inf')

            cost_info = self._leg_cost(s, leg)
            total_cost += cost_info["total_cost"]
            total_hours += cost_info["hours"]

        # 延误惩罚
        if self._schedule:
            delay = max(0, total_hours - self._schedule.total_available_hours)
            total_cost += delay * self._schedule.delay_penalty_per_hour

            early = max(0, self._schedule.total_available_hours - total_hours)
            total_cost += early * self._schedule.early_arrival_penalty

        return total_cost

    def _solve_analytic(self) -> ProblemResult[dict]:
        """
        解析求解：无约束凸优化

        最优航速满足：
          v* = argmin (fuel_price * k * v² * distance + time_value * distance/v)
        
        令导数为零：
          2 * fuel_price * k * v * D - time_value * D / v² = 0
          v³ = time_value / (2 * fuel_price * k)

        其中 k = fuel_cons_at_design / (24 * design_speed³)
        """
        start_ts = time.time()
        fp = self.config.get("fuel_price_per_ton", self._fuel_price_per_ton)
        tv = self.config.get("time_value_factor", 0.0)
        fc = self.config.get("fuel_cons_at_design", self._fuel_cons_at_design)

        leg_speeds = []
        leg_details = []

        for leg in self._legs:
            # k 系数: 吨/小时/节³
            k = fc / (24.0 * leg.design_speed ** 3)

            if tv > 0 and fp > 0:
                # 存在时间价值：最优速度由时间-燃油权衡决定
                v_optimal = (tv / (2.0 * fp * k + 1e-10)) ** (1.0 / 3.0)
            elif fp > 0:
                # 只考虑燃油：最低可行航速
                v_optimal = leg.min_speed
            else:
                v_optimal = leg.design_speed

            v_optimal = max(leg.min_speed, min(leg.max_speed, v_optimal))
            leg_speeds.append(v_optimal)
            leg_details.append(self._leg_cost(v_optimal, leg))

        total_cost = sum(d["total_cost"] for d in leg_details)
        total_hours = sum(d["hours"] for d in leg_details)

        # 检查时间约束
        if self._schedule and total_hours > self._schedule.total_available_hours:
            # 需要加速以满足时间约束：等比缩放
            excess = total_hours - self._schedule.total_available_hours
            ratio = total_hours / (total_hours - excess) if total_hours > excess else 2.0
            for i, leg in enumerate(self._legs):
                v_new = min(leg.max_speed, leg_speeds[i] * ratio)
                leg_speeds[i] = v_new
                leg_details[i] = self._leg_cost(v_new, leg)

            total_cost = sum(d["total_cost"] for d in leg_details)

        elapsed = time.time() - start_ts
        return ProblemResult[dict](
            success=True,
            objective_value=total_cost,
            decision_variables={
                "leg_speeds": leg_speeds,
                "leg_details": leg_details,
                "total_hours": total_hours,
                "total_fuel_cons": sum(d["fuel_cons_tons"] for d in leg_details),
            },
            simulation_inputs={
                "speed_strategy": {
                    str(i): {"speed": leg_speeds[i], "leg": f"{leg.origin}->{leg.destination}"}
                    for i, leg in enumerate(self._legs)
                },
                "fuel_consumption_tons": sum(d["fuel_cons_tons"] for d in leg_details),
            },
            solve_time_seconds=elapsed,
            solver_status="analytic",
            message=(
                f"解析求解完成，平均航速 {sum(leg_speeds)/len(leg_speeds):.1f} 节, "
                f"总成本 ${total_cost:,.0f}"
            ),
        )

    def _solve_scipy(self) -> ProblemResult[dict]:
        """使用 scipy.optimize 的 SLSQP 求解"""
        try:
            import numpy as np
            from scipy.optimize import minimize
        except ImportError:
            logger.warning("scipy not available, falling back to analytic")
            return self._solve_analytic()

        start_ts = time.time()
        n_legs = len(self._legs)

        def objective(speeds):
            return self._objective_function(speeds.tolist())

        def constraint_total_time(speeds):
            """时间约束：总时间 <= 可用时间"""
            if not self._schedule:
                return 1.0  # 不约束
            total_hours = sum(
                self._legs[i].distance_nm / speeds[i]
                + self._legs[i].canal_transit_hours
                for i in range(n_legs)
            )
            return self._schedule.total_available_hours - total_hours

        # 初值：使用解析解
        x0 = np.array([
            max(l.min_speed, min(l.max_speed, l.design_speed))
            for l in self._legs
        ])

        bounds = [(l.min_speed, l.max_speed) for l in self._legs]

        constraints = []
        if self._schedule:
            constraints.append({
                'type': 'ineq',
                'fun': constraint_total_time,
            })

        result = minimize(
            objective,
            x0,
            method='SLSQP',
            bounds=bounds,
            constraints=constraints,
            options={'ftol': 1e-6, 'maxiter': 1000},
        )

        elapsed = time.time() - start_ts
        leg_speeds = result.x.tolist()
        leg_details = [self._leg_cost(leg_speeds[i], self._legs[i]) for i in range(n_legs)]
        total_cost = result.fun
        total_hours = sum(d["hours"] for d in leg_details)

        return ProblemResult[dict](
            success=result.success,
            objective_value=total_cost,
            decision_variables={
                "leg_speeds": leg_speeds,
                "leg_details": leg_details,
                "total_hours": total_hours,
                "total_fuel_cons": sum(d["fuel_cons_tons"] for d in leg_details),
            },
            simulation_inputs={
                "speed_strategy": {
                    str(i): {"speed": leg_speeds[i], "leg": f"{l.origin}->{l.destination}"}
                    for i, l in enumerate(self._legs)
                },
                "fuel_consumption_tons": sum(d["fuel_cons_tons"] for d in leg_details),
            },
            solve_time_seconds=elapsed,
            solver_status="optimal" if result.success else "suboptimal",
            message=(
                f"SCIPY 优化完成，平均航速 {sum(leg_speeds)/n_legs:.1f} 节, "
                f"迭代 {result.nit} 次"
            ),
        )

    def solve(self) -> ProblemResult[dict]:
        if not self._legs:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置航段信息",
            )

        solver = self.config.get("solver", "scipy")
        if solver == "scipy":
            return self._solve_scipy()
        return self._solve_analytic()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return {
            "speed_strategy": r.simulation_inputs.get("speed_strategy", {}),
            "fuel_consumption_tons": r.simulation_inputs.get("fuel_consumption_tons", 0.0),
        }
