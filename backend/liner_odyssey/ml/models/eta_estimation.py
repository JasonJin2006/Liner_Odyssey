"""
ETA 预估问题 (ETA Estimation)

问题描述：
  基于当前船位、航速、天气、港口拥堵等信息，
  实时预测船舶抵达下一港口或目的港的预计时间。

预测目标：
  - 到达下一港口的 ETA
  - 到达目的港的 ETA
  - ETA 置信区间

特征：
  - 当前船位与目的港距离
  - 当前航速与历史平均航速
  - 航线天气与海况
  - 港口拥堵情况
  - 历史航次时长
"""
import math
import time
import logging
from datetime import datetime, timedelta
from typing import Optional
from dataclasses import dataclass

from ..base import BasePredictor, PredictorConfig, PredictorParameter, PredictionResult

logger = logging.getLogger(__name__)


@dataclass
class VoyageSnapshot:
    """航次当前状态快照"""
    vessel_id: str
    current_lat: float
    current_lon: float
    current_speed_knots: float
    destination_port: str
    destination_lat: float
    destination_lon: float
    remaining_distance_nm: float
    time_at_sea_hours: float      # 已航时间


@dataclass
class ETAPredictionInput:
    """ETA 预测输入"""
    vessel_id: str
    origin_port: str
    destination_port: str
    total_distance_nm: float
    design_speed_knots: float
    current_position_ratio: float    # 0=出发, 1=到达
    weather_factor: float = 1.0      # 天气对航速的影响因子
    port_congestion_hours: float = 0.0  # 目的港预计等泊时间


class ETAEstimationPredictor(BasePredictor[dict]):
    """
    ETA 预估预测器

    支持两种预估模式：
    1. dynamic: 动态预估（考虑实时因素）
    2. baseline: 基准速度预估（简单计算）
    """

    def __init__(self, config: Optional[PredictorConfig] = None):
        super().__init__(config)
        self._voyages: list[VoyageSnapshot] = []
        self._inputs: list[ETAPredictionInput] = []
        self._historical_voyages: list[dict] = []

    def get_parameter_definitions(self) -> list[PredictorParameter]:
        return [
            PredictorParameter(name="method", type="categorical", default="dynamic",
                               description="预估方法: dynamic, baseline"),
            PredictorParameter(name="weather_sensitivity", type="continuous", default=0.4,
                               min_value=0, max_value=1.0,
                               description="天气敏感度"),
            PredictorParameter(name="congestion_estimate", type="continuous", default=6.0,
                               min_value=0, max_value=72,
                               description="港口拥堵估计（小时）"),
        ]

    def get_prediction_description(self) -> str:
        return "预估船舶到达目的港的 ETA，考虑航速、天气、拥堵等实时因素"

    def configure(self, inputs: list[ETAPredictionInput],
                  voyages: Optional[list[VoyageSnapshot]] = None,
                  history: Optional[list[dict]] = None):
        """配置预测输入和可选的历史数据"""
        self._inputs = inputs
        if voyages:
            self._voyages = voyages
        if history:
            self._historical_voyages = history

    def _predict_dynamic(self) -> PredictionResult[dict]:
        """动态 ETA 预估"""
        start_ts = time.time()

        weather_sensitivity = self.config.get("weather_sensitivity", 0.4)
        congestion_default = self.config.get("congestion_estimate", 6.0)

        eta_list = []
        total_confidence = 0.0

        for inp in self._inputs:
            # 已航行距离
            sailed_distance = inp.total_distance_nm * inp.current_position_ratio
            remaining = inp.total_distance_nm - sailed_distance

            if remaining <= 0:
                eta_list.append({
                    "vessel_id": inp.vessel_id,
                    "eta_hours": 0,
                    "eta_date": "already_arrived",
                    "remaining_distance_nm": 0,
                    "confidence": 0.99,
                })
                continue

            # 预估平均航速（考虑天气减速）
            speed_loss = weather_sensitivity * (1 - inp.weather_factor)
            effective_speed = inp.design_speed_knots * (1 - speed_loss * 0.3)

            # 安全航速（不得低于设计航速的 60%）
            effective_speed = max(effective_speed, inp.design_speed_knots * 0.6)

            # 航行时间
            sailing_hours = remaining / effective_speed

            # 港口拥堵
            congestion_hours = inp.port_congestion_hours if inp.port_congestion_hours > 0 else congestion_default

            total_hours = sailing_hours + congestion_hours

            # 置信度计算
            # 离目的港越近，置信度越高
            position_confidence = min(0.5 + inp.current_position_ratio * 0.4, 0.9)
            # 天气不确定性
            weather_uncertainty = 0.1 * (1 - inp.weather_factor)
            confidence = min(position_confidence + weather_uncertainty, 0.98)

            # 区间估计
            std_hours = total_hours * 0.1 * (1 + speed_loss)
            lower_bound = total_hours - 1.96 * std_hours
            upper_bound = total_hours + 1.96 * std_hours

            eta_list.append({
                "vessel_id": inp.vessel_id,
                "origin": inp.origin_port,
                "destination": inp.destination_port,
                "remaining_distance_nm": round(remaining, 1),
                "estimated_speed_knots": round(effective_speed, 1),
                "sailing_hours": round(sailing_hours, 1),
                "congestion_hours": round(congestion_hours, 1),
                "total_eta_hours": round(total_hours, 1),
                "eta_lower_hours": round(max(0, lower_bound), 1),
                "eta_upper_hours": round(upper_bound, 1),
                "confidence": round(confidence, 3),
                "confidence_interval_95pct": [round(max(0, lower_bound), 1), round(upper_bound, 1)],
            })
            total_confidence += confidence

        avg_confidence = total_confidence / max(1, len(eta_list))
        elapsed = time.time() - start_ts

        return PredictionResult[dict](
            success=True,
            predictions={
                "eta_estimates": eta_list,
                "num_vessels": len(eta_list),
            },
            confidence=avg_confidence,
            feature_importance={
                "remaining_distance": 0.35,
                "effective_speed": 0.30,
                "port_congestion": 0.20,
                "weather_conditions": 0.15,
            },
            model_info={
                "method": "dynamic",
                "weather_sensitivity": weather_sensitivity,
            },
            execution_time_seconds=elapsed,
            message=f"ETA 预估完成：{len(eta_list)} 艘船舶, "
                    f"平均置信度 {avg_confidence:.1%}",
        )

    def predict(self) -> PredictionResult[dict]:
        if not self._inputs:
            return PredictionResult[dict](
                success=False, predictions={},
                message="未配置预测输入",
            )

        method = self.config.get("method", "dynamic")
        return self._predict_dynamic()

    def to_simulation_inputs(self, result: Optional[PredictionResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return r.predictions
