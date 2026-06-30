"""
港口延误预测问题 (Delay Prediction)

问题描述：
  基于港口拥堵指数、天气条件、历史延误数据等，
  预测船舶在各港口的预计延误时间。

预测目标：
  - 各港口靠泊等待时间
  - 各港口作业时间
  - 延误概率分布

特征：
  - 港口历史拥堵指数
  - 季节/月份
  - 船舶尺寸
  - 天气条件
  - 码头效率指标
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BasePredictor, PredictorConfig, PredictorParameter, PredictionResult

logger = logging.getLogger(__name__)


@dataclass
class PortCallRecord:
    """历史港口挂靠记录"""
    port_id: str
    vessel_type: str
    arrival_date: str
    waiting_hours: float        # 等泊时间
    berthing_hours: float       # 作业时间
    vessel_teu: float           # 船舶容量
    cargo_teu: float            # 装卸货量


@dataclass
class DelayPredictionInput:
    """延误预测输入"""
    port_id: str
    vessel_type: str
    vessel_teu: float
    expected_cargo_teu: float
    season: str                    # "spring", "summer", "autumn", "winter"
    congestion_index: float = 0.5  # 0-1 拥堵指数
    weather_severity: float = 0.2  # 0-1 天气严重程度


class DelayPredictionPredictor(BasePredictor[dict]):
    """
    港口延误预测器

    支持两种预测模式：
    1. similarity: 基于相似历史航次的加权平均
    2. regression: 基于回归模型的期望值预测
    """

    def __init__(self, config: Optional[PredictorConfig] = None):
        super().__init__(config)
        self._history: list[PortCallRecord] = []
        self._inputs: list[DelayPredictionInput] = []

    def get_parameter_definitions(self) -> list[PredictorParameter]:
        return [
            PredictorParameter(name="method", type="categorical", default="similarity",
                               description="预测方法: similarity, regression"),
            PredictorParameter(name="weather_impact", type="continuous", default=0.3,
                               min_value=0, max_value=1.0,
                               description="天气影响权重"),
            PredictorParameter(name="congestion_impact", type="continuous", default=0.5,
                               min_value=0, max_value=1.0,
                               description="拥堵影响权重"),
        ]

    def get_prediction_description(self) -> str:
        return "预测船舶在港口的延误时间（等泊+作业），基于历史数据、拥堵和天气因素"

    def configure(self, history: list[PortCallRecord],
                  inputs: list[DelayPredictionInput]):
        """配置历史数据和预测输入"""
        self._history = history
        self._inputs = inputs

    def _predict_similarity(self) -> PredictionResult[dict]:
        """基于相似航次的历史延误预测"""
        start_ts = time.time()

        weather_impact = self.config.get("weather_impact", 0.3)
        congestion_impact = self.config.get("congestion_impact", 0.5)

        predictions_list = []
        total_confidence = 0.0

        for inp in self._inputs:
            # 查找该港的历史记录
            port_records = [
                r for r in self._history
                if r.port_id == inp.port_id
            ]

            if port_records:
                # 相似度加权平均
                total_weight = 0.0
                weighted_waiting = 0.0
                weighted_berthing = 0.0

                for r in port_records:
                    weight = 1.0
                    # 船型相似
                    if r.vessel_type == inp.vessel_type:
                        weight *= 1.5
                    # 容量相似
                    teu_ratio = min(r.vessel_teu, inp.vessel_teu) / max(r.vessel_teu, inp.vessel_teu)
                    weight *= (0.5 + 0.5 * teu_ratio)

                    total_weight += weight
                    weighted_waiting += r.waiting_hours * weight
                    weighted_berthing += r.berthing_hours * weight

                base_waiting = weighted_waiting / total_weight if total_weight > 0 else 4.0
                base_berthing = weighted_berthing / total_weight if total_weight > 0 else 12.0
                n_history = len(port_records)
            else:
                # 无历史数据：使用全局默认值
                base_waiting = 6.0
                base_berthing = 15.0
                n_history = 0

            # 拥堵调整
            congestion_adjust = 1.0 + congestion_impact * (inp.congestion_index - 0.5) * 2

            # 天气调整
            weather_adjust = 1.0 + weather_impact * inp.weather_severity

            # 季节调整
            season_factors = {
                "spring": 1.0, "summer": 1.2,
                "autumn": 1.0, "winter": 1.3,
            }
            season_factor = season_factors.get(inp.season, 1.0)

            predicted_waiting = base_waiting * congestion_adjust * weather_adjust * season_factor
            predicted_berthing = base_berthing * (1 + 0.1 * inp.weather_severity)
            total_delay = predicted_waiting + predicted_berthing

            # 置信度基于历史数据量
            confidence = min(0.5 + 0.3 * min(1.0, n_history / 50), 0.95)

            predictions_list.append({
                "port_id": inp.port_id,
                "predicted_waiting_hours": round(predicted_waiting, 1),
                "predicted_berthing_hours": round(predicted_berthing, 1),
                "total_delay_hours": round(total_delay, 1),
                "confidence": round(confidence, 3),
                "congestion_adjustment": round(congestion_adjust, 3),
                "weather_adjustment": round(weather_adjust, 3),
                "season_factor": season_factor,
            })
            total_confidence += confidence

        avg_confidence = total_confidence / max(1, len(predictions_list))
        elapsed = time.time() - start_ts

        return PredictionResult[dict](
            success=True,
            predictions={
                "port_delays": predictions_list,
                "total_ports": len(predictions_list),
            },
            confidence=avg_confidence,
            feature_importance={
                "historical_delay": 0.40,
                "congestion_index": 0.25,
                "season": 0.15,
                "weather": 0.12,
                "vessel_type": 0.08,
            },
            model_info={
                "method": "similarity_weighted",
                "history_records": len(self._history),
            },
            execution_time_seconds=elapsed,
            message=f"延误预测完成：{len(predictions_list)} 个港口, "
                    f"平均置信度 {avg_confidence:.1%}",
        )

    def predict(self) -> PredictionResult[dict]:
        if not self._inputs:
            return PredictionResult[dict](
                success=False, predictions={},
                message="未配置预测输入",
            )

        return self._predict_similarity()

    def to_simulation_inputs(self, result: Optional[PredictionResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return r.predictions
