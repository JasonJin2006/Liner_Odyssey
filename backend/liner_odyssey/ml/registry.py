"""ML 预测器注册中心"""
from typing import Optional
from .base import BasePredictor


_registry: dict[str, type[BasePredictor]] = {}


def register_predictor(name: str, predictor_class: type[BasePredictor]):
    """注册预测器"""
    _registry[name] = predictor_class


def get_predictor(name: str) -> Optional[type[BasePredictor]]:
    """获取预测器类"""
    return _registry.get(name)


def list_predictors() -> list[str]:
    """列出所有已注册预测器"""
    return list(_registry.keys())


def get_prediction_description(name: str) -> Optional[dict]:
    """获取预测器描述"""
    cls = _registry.get(name)
    if cls is None:
        return None
    instance = cls()
    return instance.describe()


def _auto_register():
    """自动导入并注册所有预测器"""
    models_to_register = [
        ("demand_forecast", "DemandForecastPredictor", "demand_forecast"),
        ("delay_prediction", "DelayPredictionPredictor", "delay_prediction"),
        ("eta_estimation", "ETAEstimationPredictor", "eta_estimation"),
        ("speed_recommendation", "SpeedRecommendationPredictor", "speed_recommendation"),
        ("anomaly_detection", "AnomalyDetectionPredictor", "anomaly_detection"),
        ("fuel_consumption", "FuelConsumptionPredictor", "fuel_consumption"),
        ("container_flow", "ContainerFlowPredictor", "container_flow"),
    ]

    import logging
    logger = logging.getLogger(__name__)

    for name, class_name, module_path in models_to_register:
        try:
            import importlib
            module = importlib.import_module(
                f".models.{module_path}", package="liner_odyssey.ml"
            )
            cls = getattr(module, class_name)
            register_predictor(name, cls)
        except (ImportError, AttributeError) as e:
            logger.debug(f"Predictor '{name}' not registered: {e}")


def _register_all():
    """手动注册所有已导入的预测器"""
    from .models.demand_forecast import DemandForecastPredictor
    register_predictor("demand_forecast", DemandForecastPredictor)

    from .models.delay_prediction import DelayPredictionPredictor
    register_predictor("delay_prediction", DelayPredictionPredictor)

    from .models.eta_estimation import ETAEstimationPredictor
    register_predictor("eta_estimation", ETAEstimationPredictor)

    from .models.speed_recommendation import SpeedRecommendationPredictor
    register_predictor("speed_recommendation", SpeedRecommendationPredictor)

    from .models.anomaly_detection import AnomalyDetectionPredictor
    register_predictor("anomaly_detection", AnomalyDetectionPredictor)

    from .models.fuel_consumption import FuelConsumptionPredictor
    register_predictor("fuel_consumption", FuelConsumptionPredictor)

    from .models.container_flow import ContainerFlowPredictor
    register_predictor("container_flow", ContainerFlowPredictor)
