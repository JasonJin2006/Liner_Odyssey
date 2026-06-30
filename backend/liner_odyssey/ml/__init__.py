"""机器学习预测问题模块

提供 7 个航运业预测问题的基类、注册机制和具体实现。
参照 optimization 模块的架构设计。

预测问题列表：
  1. 货运量预测 (DemandForecast)
  2. 港口延误预测 (DelayPrediction)
  3. ETA 预估 (ETAEstimation)
  4. 航速建议 (SpeedRecommendation)
  5. 异常检测 (AnomalyDetection)
  6. 燃油消耗预测 (FuelConsumptionPrediction)
  7. 集装箱货流预测 (ContainerFlowPrediction)
"""
from .base import BasePredictor, PredictorConfig, PredictorParameter, PredictionResult
from .registry import register_predictor, get_predictor, list_predictors, _register_all

from .models.demand_forecast import DemandForecastPredictor
from .models.delay_prediction import DelayPredictionPredictor
from .models.eta_estimation import ETAEstimationPredictor
from .models.speed_recommendation import SpeedRecommendationPredictor
from .models.anomaly_detection import AnomalyDetectionPredictor
from .models.fuel_consumption import FuelConsumptionPredictor
from .models.container_flow import ContainerFlowPredictor

# 自动注册所有预测器
_register_all()

__all__ = [
    "BasePredictor",
    "PredictorConfig",
    "PredictorParameter",
    "PredictionResult",
    "register_predictor",
    "get_predictor",
    "list_predictors",
    "DemandForecastPredictor",
    "DelayPredictionPredictor",
    "ETAEstimationPredictor",
    "SpeedRecommendationPredictor",
    "AnomalyDetectionPredictor",
    "FuelConsumptionPredictor",
    "ContainerFlowPredictor",
]
