"""
货运量预测问题 (Demand Forecast)

问题描述：
  基于历史货运数据、宏观经济指标、季节性因素等，
  预测未来一段时间内各航线/港口的集装箱货运量。

预测目标：
  - 按航线预测 TEU 货量
  - 按港口预测 TEU 货量
  - 预测区间：周/月/季度

使用模型：
  - 时间序列：SARIMA、Prophet
  - 机器学习：XGBoost、LightGBM
  - 深度学习：LSTM

当前实现：基于统计规律的启发式预测（作为 baseline）
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BasePredictor, PredictorConfig, PredictorParameter, PredictionResult

logger = logging.getLogger(__name__)


@dataclass
class HistoricalDemand:
    """历史货运量数据点"""
    route_id: str
    origin: str
    destination: str
    date: str           # YYYY-MM-DD
    volume_teu: float
    direction: str      # "eastbound" / "westbound" / "northbound" / "southbound"


@dataclass
class ForecastInput:
    """预测输入"""
    route_id: str
    origin: str
    destination: str
    forecast_horizon_days: int      # 预测天数
    seasonal_factor: float = 1.0    # 季节性因子
    growth_rate_pct: float = 3.0    # 年增长率 (%)
    market_condition: str = "normal"  # "normal", "boom", "recession"


class DemandForecastPredictor(BasePredictor[dict]):
    """
    货运量预测器

    支持两种预测模式：
    1. statistical: 基于统计规律的时间序列预测
    2. trend: 基于趋势和季节性的简单预测
    """

    def __init__(self, config: Optional[PredictorConfig] = None):
        super().__init__(config)
        self._historical_data: list[HistoricalDemand] = []
        self._forecast_inputs: list[ForecastInput] = []

    def get_parameter_definitions(self) -> list[PredictorParameter]:
        return [
            PredictorParameter(name="method", type="categorical", default="statistical",
                               description="预测方法: statistical, trend"),
            PredictorParameter(name="seasonal_strength", type="continuous", default=0.3,
                               min_value=0, max_value=1.0,
                               description="季节性强度 (0-1)"),
            PredictorParameter(name="confidence_level", type="continuous", default=0.95,
                               min_value=0.5, max_value=0.99,
                               description="置信水平"),
            PredictorParameter(name="min_history_days", type="integer", default=90,
                               min_value=30, max_value=730,
                               description="最少历史天数要求"),
        ]

    def get_prediction_description(self) -> str:
        return "预测各航线未来集装箱货运量（TEU），基于历史趋势和季节性因素"

    def configure(self, historical_data: list[HistoricalDemand],
                  forecast_inputs: list[ForecastInput]):
        """配置历史数据和预测输入"""
        self._historical_data = historical_data
        self._forecast_inputs = forecast_inputs

    def _predict_statistical(self) -> PredictionResult[dict]:
        """
        统计预测方法：
        1. 计算历史日均货量
        2. 应用趋势增长率
        3. 叠加季节性因子
        4. 生成置信区间
        """
        start_ts = time.time()
        seasonal_strength = self.config.get("seasonal_strength", 0.3)
        confidence_level = self.config.get("confidence_level", 0.95)

        # Z-score for confidence interval
        z_scores = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}
        z = z_scores.get(confidence_level, 1.96)

        # 聚合历史数据按航线
        route_history: dict[str, list[float]] = {}
        for h in self._historical_data:
            key = h.route_id
            if key not in route_history:
                route_history[key] = []
            route_history[key].append(h.volume_teu)

        forecasts = []
        total_forecast_teu = 0.0
        feature_importance = {}

        for fi in self._forecast_inputs:
            key = fi.route_id
            daily_rate = 0.0
            std_dev = 0.0

            if key in route_history and route_history[key]:
                vals = route_history[key]
                daily_rate = sum(vals) / len(vals)
                if len(vals) > 1:
                    variance = sum((v - daily_rate) ** 2 for v in vals) / (len(vals) - 1)
                    std_dev = math.sqrt(variance)
            else:
                # 无历史数据：使用全局平均值
                all_vals = [v for vals in route_history.values() for v in vals]
                if all_vals:
                    daily_rate = sum(all_vals) / len(all_vals)
                    if len(all_vals) > 1:
                        variance = sum((v - daily_rate) ** 2 for v in all_vals) / (len(all_vals) - 1)
                        std_dev = math.sqrt(variance)

            # 应用增长趋势
            daily_growth = (1 + fi.growth_rate_pct / 100) ** (1 / 365) - 1
            growth_factor = (1 + daily_growth) ** (fi.forecast_horizon_days / 2)

            # 季节性调整
            seasonal_adjustment = 1.0 + seasonal_strength * (fi.seasonal_factor - 1.0)

            # 市场状况调整
            market_adjustments = {"normal": 1.0, "boom": 1.15, "recession": 0.85}
            market_factor = market_adjustments.get(fi.market_condition, 1.0)

            # 总预测
            predicted = daily_rate * fi.forecast_horizon_days * growth_factor * seasonal_adjustment * market_factor
            margin = z * std_dev * math.sqrt(fi.forecast_horizon_days) * growth_factor

            forecasts.append({
                "route_id": fi.route_id,
                "origin": fi.origin,
                "destination": fi.destination,
                "horizon_days": fi.forecast_horizon_days,
                "predicted_teu": round(predicted, 0),
                "lower_bound": round(predicted - margin, 0),
                "upper_bound": round(predicted + margin, 0),
                "confidence_level": confidence_level,
                "daily_rate_teu": round(daily_rate, 1),
                "growth_factor": round(growth_factor, 4),
                "seasonal_adjustment": round(seasonal_adjustment, 4),
                "market_factor": market_factor,
            })
            total_forecast_teu += predicted

        feature_importance = {
            "historical_daily_rate": 0.35,
            "growth_trend": 0.25,
            "seasonality": 0.20,
            "market_condition": 0.15,
            "random_variation": 0.05,
        }

        elapsed = time.time() - start_ts
        return PredictionResult[dict](
            success=True,
            predictions={
                "forecasts": forecasts,
                "total_forecast_teu": round(total_forecast_teu, 0),
                "num_routes": len(forecasts),
            },
            confidence=confidence_level,
            feature_importance=feature_importance,
            model_info={
                "method": "statistical",
                "seasonal_strength": seasonal_strength,
                "confidence_level": confidence_level,
            },
            execution_time_seconds=elapsed,
            message=f"统计预测完成：{len(forecasts)} 条航线, 总计 {total_forecast_teu:,.0f} TEU",
        )

    def _predict_trend(self) -> PredictionResult[dict]:
        """
        趋势预测方法：基于移动平均和趋势线的简单预测
        """
        start_ts = time.time()

        # 计算各航线的趋势
        route_trends: dict[str, dict] = {}
        for h in self._historical_data:
            key = h.route_id
            if key not in route_trends:
                route_trends[key] = {"volumes": [], "dates": []}
            route_trends[key]["volumes"].append(h.volume_teu)
            route_trends[key]["dates"].append(h.date)

        forecasts = []
        for fi in self._forecast_inputs:
            key = fi.route_id
            if key in route_trends and len(route_trends[key]["volumes"]) >= 2:
                volumes = route_trends[key]["volumes"]
                n = len(volumes)
                # 简单线性趋势
                x_avg = (n - 1) / 2
                y_avg = sum(volumes) / n
                num = sum(i * v for i, v in enumerate(volumes)) - n * x_avg * y_avg
                den = sum(i ** 2 for i in range(n)) - n * x_avg ** 2
                slope = num / den if den != 0 else 0
                intercept = y_avg - slope * x_avg

                # 预测未来
                predicted = (intercept + slope * (n + fi.forecast_horizon_days / 2)) * fi.forecast_horizon_days
                predicted *= (1 + (fi.seasonal_factor - 1) * 0.3)
            else:
                predicted = 1000 * fi.forecast_horizon_days / 30  # 默认值

            forecasts.append({
                "route_id": fi.route_id,
                "predicted_teu": round(max(predicted, 0), 0),
            })

        elapsed = time.time() - start_ts
        return PredictionResult[dict](
            success=True,
            predictions={"forecasts": forecasts},
            confidence=0.7,
            model_info={"method": "trend_linear"},
            execution_time_seconds=elapsed,
            message=f"趋势预测完成：{len(forecasts)} 条航线",
        )

    def predict(self) -> PredictionResult[dict]:
        if not self._forecast_inputs:
            return PredictionResult[dict](
                success=False, predictions={},
                message="未配置预测输入",
            )

        method = self.config.get("method", "statistical")
        if method == "trend":
            return self._predict_trend()
        return self._predict_statistical()

    def to_simulation_inputs(self, result: Optional[PredictionResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return r.predictions
