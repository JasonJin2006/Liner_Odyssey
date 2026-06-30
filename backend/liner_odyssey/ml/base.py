"""ML 预测问题基类"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional, Generic, TypeVar

T = TypeVar('T')  # 预测结果类型


@dataclass
class PredictorParameter:
    """预测器参数描述"""
    name: str
    description: str
    type: str                     # "continuous" / "integer" / "categorical"
    default: Any = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None


@dataclass
class PredictorConfig:
    """预测器配置"""
    name: str
    description: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)

    def set(self, key: str, value: Any):
        self.parameters[key] = value

    def get(self, key: str, default=None) -> Any:
        return self.parameters.get(key, default)


@dataclass
class PredictionResult(Generic[T]):
    """预测结果"""
    success: bool
    predictions: T                    # 预测值
    confidence: float = 0.0           # 置信度 (0-1)
    feature_importance: dict[str, float] = field(default_factory=dict)
    model_info: dict[str, Any] = field(default_factory=dict)
    execution_time_seconds: float = 0.0
    message: str = ""


class BasePredictor(ABC, Generic[T]):
    """预测器基类

    使用方式：
    1. 子类继承 BasePredictor，实现抽象方法
    2. 设置配置参数
    3. 调用 predict() 进行预测
    4. 用 to_simulation_inputs() 包装结果
    """

    def __init__(self, config: Optional[PredictorConfig] = None):
        self.config = config or PredictorConfig(name=self.__class__.__name__)
        self.result: Optional[PredictionResult] = None

    @abstractmethod
    def get_parameter_definitions(self) -> list[PredictorParameter]:
        """返回预测器的所有参数定义"""
        ...

    @abstractmethod
    def get_prediction_description(self) -> str:
        """返回预测任务的文字描述"""
        ...

    @abstractmethod
    def predict(self) -> PredictionResult[T]:
        """执行预测，返回结果"""
        ...

    def to_simulation_inputs(self, result: Optional[PredictionResult] = None) -> dict[str, Any]:
        """将预测结果映射为仿真平台的输入参数"""
        r = result or self.result
        if r is None or not r.success:
            return {}
        return r.predictions if isinstance(r.predictions, dict) else {"value": r.predictions}

    def describe(self) -> dict:
        """返回预测器的结构化描述"""
        return {
            "name": self.config.name,
            "description": self.config.description,
            "task": self.get_prediction_description(),
            "parameters": [
                {"name": p.name, "type": p.type, "default": p.default,
                 "min": p.min_value, "max": p.max_value}
                for p in self.get_parameter_definitions()
            ],
            "config": dict(self.config.parameters),
        }
