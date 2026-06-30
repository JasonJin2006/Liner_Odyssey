"""ML 预测模型实现"""
from .demand_forecast import DemandForecastPredictor
from .delay_prediction import DelayPredictionPredictor
from .eta_estimation import ETAEstimationPredictor
from .speed_recommendation import SpeedRecommendationPredictor
from .anomaly_detection import AnomalyDetectionPredictor
from .fuel_consumption import FuelConsumptionPredictor
from .container_flow import ContainerFlowPredictor

__all__ = [
    "DemandForecastPredictor",
    "DelayPredictionPredictor",
    "ETAEstimationPredictor",
    "SpeedRecommendationPredictor",
    "AnomalyDetectionPredictor",
    "FuelConsumptionPredictor",
    "ContainerFlowPredictor",
]
