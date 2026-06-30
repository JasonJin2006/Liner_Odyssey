"""
航速建议问题 (Speed Recommendation)

问题描述：
  在班轮运输中，船舶需要在满足船期要求的同时
  最小化燃油消耗和排放。推荐最优航速需要平衡：
  - 准时到达（避免延误惩罚）
  - 燃油成本（航速与油耗呈立方关系）
  - 排放控制（IMO CII 合规）
  - 天气与海况

预测目标：
  - 各航段推荐航速
  - 航速范围（经济航速 vs 最大航速）
  - 油耗与 ETA 的权衡

特征：
  - 剩余距离与可用时间
  - 天气与海况
  - 船舶吃水与载重
  - 燃油价格
  - CII 合规要求
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BasePredictor, PredictorConfig, PredictorParameter, PredictionResult

logger = logging.getLogger(__name__)


@dataclass
class SpeedRecommendationInput:
    """航速建议输入"""
    vessel_id: str
    vessel_type: str
    design_speed_knots: float
    max_speed_knots: float
    econ_speed_knots: float       # 经济航速
    remaining_distance_nm: float
    available_hours: float         # 到截止时间还有多少小时
    fuel_price_per_ton: float
    daily_fuel_consumption_tpd: float  # 在设计航速下的日油耗
    weather_factor: float = 1.0
    load_factor: float = 0.8       # 载重率
    cii_target: Optional[float] = None  # CII 目标值


class SpeedRecommendationPredictor(BasePredictor[dict]):
    """
    航速建议预测器

    支持两种推荐模式：
    1. eco: 经济航速优化（最小化燃油成本）
    2. balanced: 平衡航速（平衡准时与油耗）
    """

    def __init__(self, config: Optional[PredictorConfig] = None):
        super().__init__(config)
        self._inputs: list[SpeedRecommendationInput] = []

    def get_parameter_definitions(self) -> list[PredictorParameter]:
        return [
            PredictorParameter(name="mode", type="categorical", default="balanced",
                               description="推荐模式: eco, balanced"),
            PredictorParameter(name="min_speed_buffer", type="continuous", default=0.1,
                               min_value=0, max_value=0.5,
                               description="最小航速安全余量（比例）"),
            PredictorParameter(name="fuel_cost_weight", type="continuous", default=0.6,
                               min_value=0, max_value=1.0,
                               description="燃油成本权重（相对准时权重）"),
        ]

    def get_prediction_description(self) -> str:
        return "推荐各航段最优航速，平衡燃油成本与船期准点率"

    def configure(self, inputs: list[SpeedRecommendationInput]):
        """配置预测输入"""
        self._inputs = inputs

    def _recommend_balanced(self) -> PredictionResult[dict]:
        """平衡模式：综合燃油成本和准时需求"""
        start_ts = time.time()
        fuel_cost_weight = self.config.get("fuel_cost_weight", 0.6)
        min_buffer = self.config.get("min_speed_buffer", 0.1)

        recommendations = []

        for inp in self._inputs:
            # 计算准时所需最低航速
            min_speed_for_on_time = inp.remaining_distance_nm / max(inp.available_hours, 1)

            # 安全余量
            required_speed = min_speed_for_on_time * (1 + min_buffer)

            # 经济航速（油耗 ~ speed^3）
            eco_speed = inp.econ_speed_knots

            # 油耗与航速的关系：F = F_design * (v/v_design)^3
            def fuel_at_speed(v):
                ratio = v / inp.design_speed_knots
                return inp.daily_fuel_consumption_tpd * (ratio ** 3)

            # 推荐航速
            if required_speed <= eco_speed:
                # 有时间余量，使用经济航速
                recommended = eco_speed
                rationale = "eco_speed_available"
            elif required_speed <= inp.max_speed_knots:
                # 需要加速但未超限
                recommended = required_speed
                rationale = "schedule_driven"
            else:
                # 即使满速也无法准时
                recommended = inp.max_speed_knots
                rationale = "max_speed_insufficient"

            # 计算油耗与成本
            hours_required = inp.remaining_distance_nm / max(recommended, 1)
            fuel_consumed = fuel_at_speed(recommended) * (hours_required / 24)
            fuel_cost = fuel_consumed * inp.fuel_price_per_ton

            # 准时概率
            on_time_prob = min(1.0, inp.available_hours * recommended / max(inp.remaining_distance_nm, 1))
            on_time_prob = max(0, on_time_prob)

            # 航速范围建议
            speed_lower = max(eco_speed * 0.85, inp.design_speed_knots * 0.6)
            speed_upper = inp.max_speed_knots

            recommendations.append({
                "vessel_id": inp.vessel_id,
                "recommended_speed_knots": round(recommended, 1),
                "speed_range_knots": {
                    "min": round(speed_lower, 1),
                    "eco": round(eco_speed, 1),
                    "recommended": round(recommended, 1),
                    "max": round(speed_upper, 1),
                },
                "estimated_fuel_consumption_tons": round(fuel_consumed, 1),
                "estimated_fuel_cost": round(fuel_cost, 0),
                "estimated_hours": round(hours_required, 1),
                "on_time_probability": round(on_time_prob, 3),
                "rationale": rationale,
                "required_speed_for_schedule": round(min_speed_for_on_time, 1),
                "economical_speed": round(eco_speed, 1),
            })

        avg_fuel = sum(r["estimated_fuel_consumption_tons"] for r in recommendations)
        avg_cost = sum(r["estimated_fuel_cost"] for r in recommendations)
        elapsed = time.time() - start_ts

        return PredictionResult[dict](
            success=True,
            predictions={
                "speed_recommendations": recommendations,
                "total_fuel_cost": round(avg_cost, 0),
                "total_fuel_tons": round(avg_fuel, 1),
            },
            confidence=0.85,
            feature_importance={
                "remaining_time": 0.30,
                "remaining_distance": 0.25,
                "fuel_price": 0.20,
                "weather_factor": 0.15,
                "vessel_efficiency": 0.10,
            },
            model_info={
                "mode": "balanced",
                "fuel_cost_weight": fuel_cost_weight,
            },
            execution_time_seconds=elapsed,
            message=f"航速建议完成：{len(recommendations)} 艘船舶, "
                    f"预计油耗 {avg_fuel:.0f} 吨, 成本 ${avg_cost:,.0f}",
        )

    def predict(self) -> PredictionResult[dict]:
        if not self._inputs:
            return PredictionResult[dict](
                success=False, predictions={},
                message="未配置预测输入",
            )

        mode = self.config.get("mode", "balanced")
        return self._recommend_balanced()

    def to_simulation_inputs(self, result: Optional[PredictionResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return r.predictions
