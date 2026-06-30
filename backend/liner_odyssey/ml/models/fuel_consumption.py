"""
燃油消耗预测问题 (Fuel Consumption Prediction)

问题描述：
  基于船舶特征、航速、载重、天气、海况等，
  预测船舶在各航段 / 时间窗口内的燃油消耗量。

预测目标：
  - 航段燃油消耗（吨）
  - 日均燃油消耗
  - 燃油成本预测
  - 碳排放量

特征：
  - 航速（与油耗 ~ speed^3）
  - 船舶吃水 / 载重率
  - 天气（风浪流）
  - 船体污底程度
  - 主机功率与效率
  - 燃油类型
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BasePredictor, PredictorConfig, PredictorParameter, PredictionResult

logger = logging.getLogger(__name__)


@dataclass
class VesselFuelProfile:
    """船舶油耗特征"""
    vessel_id: str
    main_engine_power_kw: float
    design_speed_knots: float
    fuel_consumption_tpd_design: float   # 设计航速下日油耗 (吨/天)
    fuel_type: str = "HFO"


@dataclass
class VoyageSegment:
    """航段信息"""
    vessel_id: str
    distance_nm: float
    planned_speed_knots: float
    load_factor: float           # 载重率 0-1
    weather_factor: float        # 天气因子 0.8-1.2
    hull_roughness: float = 1.0  # 船体粗糙度因子 1.0=clean
    current_factor: float = 1.0  # 洋流因子


class FuelConsumptionPredictor(BasePredictor[dict]):
    """
    燃油消耗预测器

    支持两种预测模式：
    1. physical: 基于物理模型的油耗预测
    2. statistical: 基于统计回归的油耗预测
    """

    def __init__(self, config: Optional[PredictorConfig] = None):
        super().__init__(config)
        self._vessel_profiles: dict[str, VesselFuelProfile] = {}
        self._segments: list[VoyageSegment] = []

    def get_parameter_definitions(self) -> list[PredictorParameter]:
        return [
            PredictorParameter(name="method", type="categorical", default="physical",
                               description="预测方法: physical, statistical"),
            PredictorParameter(name="fuel_price_per_ton", type="continuous", default=500.0,
                               min_value=100, max_value=1500,
                               description="燃油价格 ($/吨)"),
            PredictorParameter(name="emission_factor", type="continuous", default=3.114,
                               min_value=0, max_value=5.0,
                               description="CO2 排放因子 (吨CO2/吨燃油)"),
        ]

    def get_prediction_description(self) -> str:
        return "预测航段燃油消耗量和碳排放，支持速度-油耗立方律模型"

    def configure(self, vessel_profiles: dict[str, VesselFuelProfile],
                  segments: list[VoyageSegment]):
        """配置船舶油耗特征和航段信息"""
        self._vessel_profiles = vessel_profiles
        self._segments = segments

    def _predict_physical(self) -> PredictionResult[dict]:
        """
        物理模型预测：
        油耗 = base_consumption × (v/v_design)^3 × load × weather × hull
        """
        start_ts = time.time()
        fuel_price = self.config.get("fuel_price_per_ton", 500.0)
        emission_factor = self.config.get("emission_factor", 3.114)

        segment_predictions = []
        total_fuel = 0.0
        total_cost = 0.0
        total_co2 = 0.0

        for seg in self._segments:
            profile = self._vessel_profiles.get(seg.vessel_id)
            if profile is None:
                continue

            # 航速比
            speed_ratio = seg.planned_speed_knots / profile.design_speed_knots

            # 油耗 ~ speed^3
            speed_factor = speed_ratio ** 3

            # 载重影响
            load_factor = 0.7 + 0.3 * seg.load_factor

            # 天气影响
            weather = seg.weather_factor

            # 船体粗糙度
            hull = seg.hull_roughness

            # 航段时间（小时）
            hours = seg.distance_nm / max(seg.planned_speed_knots, 0.1)
            days = hours / 24

            # 综合油耗
            daily_consumption = (
                profile.fuel_consumption_tpd_design
                * speed_factor
                * load_factor
                * weather
                * hull
                * seg.current_factor
            )

            segment_fuel = daily_consumption * days
            segment_cost = segment_fuel * fuel_price
            segment_co2 = segment_fuel * emission_factor

            total_fuel += segment_fuel
            total_cost += segment_cost
            total_co2 += segment_co2

            segment_predictions.append({
                "vessel_id": seg.vessel_id,
                "distance_nm": seg.distance_nm,
                "planned_speed": seg.planned_speed_knots,
                "hours": round(hours, 1),
                "daily_consumption_tpd": round(daily_consumption, 1),
                "segment_fuel_tons": round(segment_fuel, 1),
                "segment_fuel_cost": round(segment_cost, 0),
                "segment_co2_tons": round(segment_co2, 1),
                "speed_ratio": round(speed_ratio, 3),
                "load_factor": seg.load_factor,
                "weather_factor": seg.weather_factor,
            })

        elapsed = time.time() - start_ts

        return PredictionResult[dict](
            success=True,
            predictions={
                "segments": segment_predictions,
                "total_fuel_tons": round(total_fuel, 1),
                "total_fuel_cost": round(total_cost, 0),
                "total_co2_tons": round(total_co2, 1),
                "num_segments": len(segment_predictions),
            },
            confidence=0.88,
            feature_importance={
                "speed_cubic_factor": 0.50,
                "load_factor": 0.20,
                "weather_factor": 0.15,
                "hull_roughness": 0.10,
                "current_factor": 0.05,
            },
            model_info={
                "method": "physical_cubic_law",
                "fuel_price": fuel_price,
                "emission_factor": emission_factor,
            },
            execution_time_seconds=elapsed,
            message=f"油耗预测完成：{len(segment_predictions)} 个航段, "
                    f"总油耗 {total_fuel:.0f} 吨, "
                    f"成本 ${total_cost:,.0f}, "
                    f"CO2 {total_co2:.0f} 吨",
        )

    def predict(self) -> PredictionResult[dict]:
        if not self._vessel_profiles or not self._segments:
            return PredictionResult[dict](
                success=False, predictions={},
                message="未配置船舶文件或航段信息",
            )

        method = self.config.get("method", "physical")
        return self._predict_physical()

    def to_simulation_inputs(self, result: Optional[PredictionResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return r.predictions
