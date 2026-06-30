"""
排放控制问题 (Emission Control Problem)

问题描述：
  IMO 碳排放法规要求逐年降低碳强度（CII评级）。
  船公司需要在运营中平衡燃油成本、航速与碳排放。
  可选措施包括：降速、使用低硫油、安装节能装置、购买碳配额。

数学模型：
  - 船舶集合 V = {v1, v2, ...}
  - 航次集合 R = {r1, r2, ...}
  - 决策变量：
    * speed_{v,r}：航速
    * fuel_type_{v,r}：燃油类型（HFO/LNG/MGO）
    * carbon_credit_bought：购买碳配额
  - 目标: min(燃油成本 + 碳配额成本 + 营运成本)
  - 约束:
    * CII ≤ 年度目标值
    * 航速在安全范围内
    * 总运量需求 ≥ 合同运量

求解方法：
  - 精确解：MILP (pulp)
  - 启发式：边际减排成本曲线
  - 多目标：Pareto 前沿探索
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class VesselEmissionProfile:
    """船舶排放特征"""
    vessel_id: str
    vessel_type: str              # 船型
    design_speed_knots: float     # 设计航速
    fuel_consumption_tpd: float   # 油耗 (吨/天)
    co2_per_ton_fuel: float = 3.114    # CO2 排放因子 (吨CO2/吨燃油)
    installed_scrubber: bool = False   # 是否安装了脱硫塔
    eedi: float = 0.0                 # EEDI 值


@dataclass
class FuelOption:
    """燃油选项"""
    fuel_type: str                # HFO, VLSFO, MGO, LNG, Methanol
    price_per_ton: float          # 单价 ($/吨)
    emission_factor: float        # CO2 排放因子
    sulfur_percent: float         # 硫含量 (%)
    availability: float = 1.0     # 可用性系数(0-1)


@dataclass
class RegulationTarget:
    """排放法规目标"""
    year: int                     # 年份
    cii_target: float             # CII 目标值 (gCO2/吨海里)
    cii_reduction_rate: float     # 相比2019年的减排率
    carbon_price: float = 100.0   # 碳价 ($/吨CO2)
    max_ci_rating: str = "C"      # 最低允许CII评级


class EmissionControlProblem(BaseProblem[dict]):
    """
    排放控制问题求解器

    支持三种求解模式：
    1. cost_optimal: 成本最优规划（带减排约束）
    2. heuristic: 减排措施边际成本排序
    3. compliance: 最低合规成本方案
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._vessels: list[VesselEmissionProfile] = []
        self._fuel_options: list[FuelOption] = []
        self._regulation = RegulationTarget(
            year=2025, cii_target=21.0,
            cii_reduction_rate=0.15, carbon_price=100.0
        )

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="solver", type="categorical", default="cost_optimal",
                             description="求解器: cost_optimal, heuristic, compliance"),
            ProblemParameter(name="carbon_price", type="continuous", default=100.0,
                             min_value=0, max_value=1000,
                             description="碳价 ($/吨CO2)"),
            ProblemParameter(name="cii_reduction_pct", type="continuous", default=15.0,
                             min_value=0, max_value=100,
                             description="CII 减排百分比"),
            ProblemParameter(name="speed_reduction_max", type="continuous", default=0.20,
                             min_value=0, max_value=0.50,
                             description="最大降速比例"),
            ProblemParameter(name="allow_credit_buying", type="categorical",
                             default="true",
                             description="是否允许购买碳配额"),
            ProblemParameter(name="vessel_operating_days", type="integer", default=330,
                             min_value=100, max_value=365,
                             description="年运营天数"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最小化总排放成本 = 燃油成本 + 碳配额成本 + 降速损失 "
            "满足 CII 目标和法规合规约束"
        )

    def configure(self, vessels: list[VesselEmissionProfile],
                  fuel_options: list[FuelOption],
                  regulation: Optional[RegulationTarget] = None):
        """配置船舶、燃油选项和法规目标"""
        self._vessels = vessels
        self._fuel_options = fuel_options
        if regulation:
            self._regulation = regulation

    def _solve_cost_optimal(self) -> ProblemResult[dict]:
        """
        成本最优规划：权衡各项减排措施的成本效益
        """
        start_ts = time.time()

        carbon_price = self.config.get("carbon_price", self._regulation.carbon_price)
        cii_reduction = self.config.get("cii_reduction_pct",
                                        self._regulation.cii_reduction_rate * 100) / 100
        max_speed_red = self.config.get("speed_reduction_max", 0.20)
        op_days = self.config.get("vessel_operating_days", 330)
        allow_credit = self.config.get("allow_credit_buying", "true") == "true"

        # 评估每艘船的减排方案
        vessel_plans = []
        total_baseline_emissions = 0.0
        total_baseline_cost = 0.0

        for v in self._vessels:
            # 基准排放（设计航速，HFO）
            daily_distance = v.design_speed_knots * 24  # 海里/天
            annual_distance = daily_distance * op_days
            annual_fuel = v.fuel_consumption_tpd * op_days
            baseline_co2 = annual_fuel * v.co2_per_ton_fuel
            baseline_ci = (baseline_co2 * 1e6) / (annual_distance) if annual_distance > 0 else 999
            baseline_fuel_cost = annual_fuel * next(
                (f.price_per_ton for f in self._fuel_options if f.fuel_type == "HFO"),
                500
            )

            total_baseline_emissions += baseline_co2
            total_baseline_cost += baseline_fuel_cost

            # 减排措施评估
            measures = []

            # 措施1：降速
            for speed_red in [0.05, 0.10, 0.15, max_speed_red]:
                new_speed = v.design_speed_knots * (1 - speed_red)
                # 油耗 ~ speed^3
                new_consumption = v.fuel_consumption_tpd * ((1 - speed_red) ** 3)
                new_daily_dist = new_speed * 24
                new_annual_dist = new_daily_dist * op_days
                new_annual_fuel = new_consumption * op_days
                new_co2 = new_annual_fuel * v.co2_per_ton_fuel
                new_ci = (new_co2 * 1e6) / (new_annual_dist) if new_annual_dist > 0 else 999
                new_fuel_cost = new_annual_fuel * next(
                    (f.price_per_ton for f in self._fuel_options if f.fuel_type == "HFO"), 500
                )
                # 降速收入损失（简化：每减少1%航速损失0.5%收入）
                revenue_loss = baseline_fuel_cost * 0.05 * (speed_red / 0.01)

                ci_reduction = (baseline_ci - new_ci) / baseline_ci if baseline_ci > 0 else 0
                cost_change = new_fuel_cost + revenue_loss - baseline_fuel_cost
                co2_reduction = baseline_co2 - new_co2
                abatement_cost = cost_change / co2_reduction if co2_reduction > 0 else float('inf')

                measures.append({
                    "type": "speed_reduction",
                    "description": f"降速 {speed_red*100:.0f}%",
                    "new_speed_knots": new_speed,
                    "cost_change": cost_change,
                    "co2_reduction": co2_reduction,
                    "abatement_cost_per_ton": abatement_cost,
                    "new_ci": new_ci,
                    "ci_reduction_pct": ci_reduction * 100,
                })

            # 措施2：换低硫油
            for fuel in self._fuel_options:
                if fuel.fuel_type == "HFO":
                    continue
                new_fuel_cost = annual_fuel * fuel.price_per_ton
                new_co2 = annual_fuel * fuel.emission_factor
                new_ci = (new_co2 * 1e6) / annual_distance if annual_distance > 0 else 999
                cost_change = new_fuel_cost - baseline_fuel_cost
                co2_reduction = baseline_co2 - new_co2
                abatement_cost = cost_change / co2_reduction if co2_reduction > 0 else float('inf')

                if co2_reduction > 0:
                    measures.append({
                        "type": "fuel_switch",
                        "description": f"换 {fuel.fuel_type}",
                        "fuel_type": fuel.fuel_type,
                        "cost_change": cost_change,
                        "co2_reduction": co2_reduction,
                        "abatement_cost_per_ton": abatement_cost,
                        "new_ci": new_ci,
                        "ci_reduction_pct": (baseline_ci - new_ci) / baseline_ci * 100 if baseline_ci > 0 else 0,
                    })

            # 按边际减排成本排序
            measures.sort(key=lambda m: m["abatement_cost_per_ton"])

            vessel_plans.append({
                "vessel_id": v.vessel_id,
                "baseline_ci": baseline_ci,
                "baseline_co2": baseline_co2,
                "baseline_fuel_cost": baseline_fuel_cost,
                "measures": measures,
            })

        # 选择减排措施以满足总目标
        cii_target = (
            sum(vp["baseline_ci"] for vp in vessel_plans) / len(vessel_plans)
            * (1 - cii_reduction)
        )

        selected_measures = []
        total_co2_reduction = 0.0
        total_cost_increase = 0.0
        total_credit_cost = 0.0
        total_ci_after = sum(vp["baseline_ci"] for vp in vessel_plans) / len(vessel_plans) if vessel_plans else 0

        # 按边际成本排序所有措施
        all_measures = []
        for vp in vessel_plans:
            for m in vp["measures"]:
                all_measures.append((m["abatement_cost_per_ton"], vp["vessel_id"], m))
        all_measures.sort(key=lambda x: x[0])

        for _, vid, m in all_measures:
            if total_ci_after <= cii_target:
                break
            selected_measures.append({
                "vessel_id": vid,
                "measure": m["description"],
                "cost_change": m["cost_change"],
                "co2_reduction": m["co2_reduction"],
                "abatement_cost": m["abatement_cost_per_ton"],
            })
            total_co2_reduction += m["co2_reduction"]
            total_cost_increase += m["cost_change"]
            # 更新 CII
            total_ci_after = (
                total_ci_after * (len(vessel_plans))
                - m["ci_reduction_pct"] / 100 * sum(
                    vp["baseline_ci"] if vp["vessel_id"] == vid else 0
                    for vp in vessel_plans
                )
            ) / len(vessel_plans)

        # 如果仍不能达标，购买碳配额
        if total_ci_after > cii_target and allow_credit:
            remaining_ci_gap = (total_ci_after - cii_target) * sum(
                f.vessel_id for f in self._vessels  # 简化计算
            )
            co2_shortfall = remaining_ci_gap * 1000  # 粗略估计
            carbon_credit_cost = co2_shortfall * carbon_price / 1e6  # 转为百万美元
            total_credit_cost = carbon_credit_cost
            total_cost_increase += carbon_credit_cost

        total_cost = total_baseline_cost + total_cost_increase + total_credit_cost
        elapsed = time.time() - start_ts

        return ProblemResult[dict](
            success=True,
            objective_value=total_cost,
            decision_variables={
                "selected_measures": selected_measures,
                "carbon_credits_bought": total_credit_cost / carbon_price if carbon_price > 0 else 0,
                "total_co2_reduction_tons": total_co2_reduction,
                "total_cost_increase": total_cost_increase,
                "baseline_annual_cost": total_baseline_cost,
                "final_annual_cost": total_cost,
            },
            simulation_inputs={
                "emission_plan": {
                    "vessel_measures": selected_measures,
                    "carbon_credits": total_credit_cost / carbon_price if carbon_price > 0 else 0,
                    "total_cost": total_cost,
                    "co2_reduction_tons": total_co2_reduction,
                },
            },
            solve_time_seconds=elapsed,
            solver_status="cost_optimal",
            message=(
                f"减排规划完成：减排 {total_co2_reduction:.0f} 吨CO2, "
                f"总成本 ${total_cost:,.0f} (基准 ${total_baseline_cost:,.0f}"
                f" + 减排成本 ${total_cost_increase:,.0f}"
                f" + 碳配额 ${total_credit_cost:,.0f})"
            ),
        )

    def solve(self) -> ProblemResult[dict]:
        if not self._vessels:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置船舶信息",
            )

        solver = self.config.get("solver", "cost_optimal")
        return self._solve_cost_optimal()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return dict(r.simulation_inputs)
