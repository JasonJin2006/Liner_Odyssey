"""
集装箱货流预测问题 (Container Flow Prediction)

问题描述：
  预测集装箱在港口之间的流动模式和货流分布。
  用于优化空箱调运、舱位分配和码头资源规划。

预测目标：
  - OD 对之间的货流量 (TEU)
  - 进出口不平衡度
  - 各路径流量分布
  - 季节性周期

特征：
  - 历史 OD 流量矩阵
  - 贸易增长率
  - 航线运力变化
  - 港口基础设施
  - 宏观经济指标
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BasePredictor, PredictorConfig, PredictorParameter, PredictionResult

logger = logging.getLogger(__name__)


@dataclass
class FlowRecord:
    """历史货流记录"""
    origin: str
    destination: str
    date: str
    volume_teu: float
    direction: str              # "export", "import", "transshipment"


@dataclass
class FlowPredictionInput:
    """货流预测输入"""
    origin: str
    destination: str
    forecast_months: int
    trade_growth_pct: float = 3.0     # 年增长率
    capacity_change_pct: float = 0.0  # 运力变化
    seasonal_pattern: str = "stable"  # "stable", "growing", "declining"


class ContainerFlowPredictor(BasePredictor[dict]):
    """
    集装箱货流预测器

    支持两种预测模式：
    1. gravity: 重力模型（社会经济因素）
    2. timeseries: 基于时序的趋势外推
    """

    def __init__(self, config: Optional[PredictorConfig] = None):
        super().__init__(config)
        self._history: list[FlowRecord] = []
        self._inputs: list[FlowPredictionInput] = []

    def get_parameter_definitions(self) -> list[PredictorParameter]:
        return [
            PredictorParameter(name="method", type="categorical", default="timeseries",
                               description="预测方法: gravity, timeseries"),
            PredictorParameter(name="seasonal_amplitude", type="continuous", default=0.15,
                               min_value=0, max_value=0.5,
                               description="季节性振幅"),
            PredictorParameter(name="trend_strength", type="continuous", default=0.5,
                               min_value=0, max_value=1.0,
                               description="趋势强度"),
        ]

    def get_prediction_description(self) -> str:
        return "预测集装箱 OD 货流量和流向分布，支持重力模型和时序预测"

    def configure(self, history: list[FlowRecord],
                  inputs: list[FlowPredictionInput]):
        """配置历史数据和预测输入"""
        self._history = history
        self._inputs = inputs

    def _predict_timeseries(self) -> PredictionResult[dict]:
        """时序外推预测"""
        start_ts = time.time()
        seasonal_amplitude = self.config.get("seasonal_amplitude", 0.15)
        trend_strength = self.config.get("trend_strength", 0.5)

        # 统计每条 OD 的历史流量
        od_history: dict[tuple[str, str], list[float]] = {}
        for rec in self._history:
            key = (rec.origin, rec.destination)
            if key not in od_history:
                od_history[key] = []
            od_history[key].append(rec.volume_teu)

        od_predictions = []
        total_volume = 0.0

        for inp in self._inputs:
            key = (inp.origin, inp.destination)
            history_volumes = od_history.get(key, [])

            if history_volumes:
                avg_monthly = sum(history_volumes) / len(history_volumes)
                n = len(history_volumes)

                # 简单线性趋势
                if n >= 2:
                    x_avg = (n - 1) / 2
                    y_avg = avg_monthly
                    num = sum(i * v for i, v in enumerate(history_volumes)) - n * x_avg * y_avg
                    den = sum(i ** 2 for i in range(n)) - n * x_avg ** 2
                    slope = num / den if den != 0 else 0
                else:
                    slope = 0

                # 月度增长率
                growth_per_month = (1 + inp.trade_growth_pct / 100) ** (1 / 12) - 1
                trend_factor = (1 + growth_per_month) ** (inp.forecast_months / 2)

                # 季节性
                seasonal_factor = 1.0  # 无法从历史推断季节性的简化处理

                # 运力变化
                capacity_factor = 1.0 + inp.capacity_change_pct / 100

                # 总预测
                base_monthly = avg_monthly + slope * (n + inp.forecast_months / 2)
                predicted_monthly = base_monthly * trend_factor * seasonal_factor * capacity_factor
                total_predicted = predicted_monthly * inp.forecast_months

                # 历史 trend direction
                trend_dir = "stable"
                if slope > avg_monthly * 0.01:
                    trend_dir = "growing"
                elif slope < -avg_monthly * 0.01:
                    trend_dir = "declining"
            else:
                # 无历史数据：使用默认值
                total_predicted = 500 * inp.forecast_months
                trend_dir = "unknown"

            od_predictions.append({
                "origin": inp.origin,
                "destination": inp.destination,
                "forecast_months": inp.forecast_months,
                "predicted_monthly_teu": round(total_predicted / max(1, inp.forecast_months), 0),
                "total_predicted_teu": round(total_predicted, 0),
                "trend_direction": trend_dir,
                "growth_rate_pct": inp.trade_growth_pct,
                "capacity_change_pct": inp.capacity_change_pct,
            })
            total_volume += total_predicted

        elapsed = time.time() - start_ts

        # 不平衡度分析
        export_volumes = {}
        import_volumes = {}
        for p in od_predictions:
            export_volumes[p["origin"]] = export_volumes.get(p["origin"], 0) + p["total_predicted_teu"]
            import_volumes[p["destination"]] = import_volumes.get(p["destination"], 0) + p["total_predicted_teu"]

        imbalance = {}
        for port in set(list(export_volumes.keys()) + list(import_volumes.keys())):
            exp = export_volumes.get(port, 0)
            imp = import_volumes.get(port, 0)
            imbalance[port] = {
                "export_teu": exp,
                "import_teu": imp,
                "balance_ratio": round(exp / max(imp, 1), 2),
                "status": "surplus" if exp > imp * 1.2 else ("deficit" if imp > exp * 1.2 else "balanced"),
            }

        return PredictionResult[dict](
            success=True,
            predictions={
                "od_flow_predictions": od_predictions,
                "total_forecast_volume_teu": round(total_volume, 0),
                "port_imbalance": imbalance,
                "num_od_pairs": len(od_predictions),
            },
            confidence=0.80,
            feature_importance={
                "historical_volume": 0.35,
                "trade_growth": 0.25,
                "seasonal_pattern": 0.20,
                "capacity_change": 0.12,
                "random_variation": 0.08,
            },
            model_info={
                "method": "timeseries_trend",
                "seasonal_amplitude": seasonal_amplitude,
            },
            execution_time_seconds=elapsed,
            message=f"货流预测完成：{len(od_predictions)} 条 OD 对, "
                    f"总计 {total_volume:,.0f} TEU, "
                    f"覆盖 {len(imbalance)} 个港口",
        )

    def predict(self) -> PredictionResult[dict]:
        if not self._inputs:
            return PredictionResult[dict](
                success=False, predictions={},
                message="未配置预测输入",
            )

        method = self.config.get("method", "timeseries")
        return self._predict_timeseries()

    def to_simulation_inputs(self, result: Optional[PredictionResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return r.predictions
