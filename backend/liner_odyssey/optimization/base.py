"""问题求解器基类"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional, Generic, TypeVar

T = TypeVar('T')  # 求解结果类型


@dataclass
class ProblemParameter:
    """问题参数描述"""
    name: str                    # 参数名称
    description: str             # 参数描述
    type: str                    # "continuous" / "integer" / "categorical"
    default: Any = None          # 默认值
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    is_decision: bool = False    # 是否是决策变量（False=确定性参数）
    is_irrelevant: bool = False  # 是否是无关变量（设NaN/inf跳过）


@dataclass
class ProblemConfig:
    """问题配置：确定性参数 + 无关变量默认值"""
    name: str                    # 问题名称
    description: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)  # 确定性参数值
    solver: str = "default"      # 求解器选择

    def set(self, key: str, value: Any):
        self.parameters[key] = value

    def get(self, key: str, default=None) -> Any:
        return self.parameters.get(key, default)


@dataclass
class ProblemResult(Generic[T]):
    """求解结果"""
    success: bool
    objective_value: float = 0.0    # 目标函数值
    decision_variables: dict[str, Any] = field(default_factory=dict)  # 决策变量最优值
    simulation_inputs: dict[str, Any] = field(default_factory=dict)   # 映射到仿真参数的输入
    solve_time_seconds: float = 0.0
    solver_status: str = ""          # "optimal", "feasible", "infeasible", etc.
    message: str = ""


class BaseProblem(ABC, Generic[T]):
    """问题求解器基类

    使用方式：
    1. 子类继承 BaseProblem，实现抽象方法
    2. 设置确定性参数 (ProblemConfig)
    3. 调用 solve() 求解决策变量
    4. 用 to_simulation_inputs() 包装结果供仿真使用
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        self.config = config or ProblemConfig(name=self.__class__.__name__)
        self.result: Optional[ProblemResult] = None

    @abstractmethod
    def get_parameter_definitions(self) -> list[ProblemParameter]:
        """返回问题的所有参数定义（确定性的 + 决策变量 + 无关变量）"""
        ...

    @abstractmethod
    def get_objective_description(self) -> str:
        """返回目标函数的文字描述"""
        ...

    @abstractmethod
    def solve(self) -> ProblemResult[T]:
        """求解问题，返回结果"""
        ...

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict[str, Any]:
        """
        将求解结果映射为仿真平台的输入参数

        默认实现：直接将 decision_variables 作为仿真输入返回。
        子类可以覆盖此方法进行复杂映射。
        """
        r = result or self.result
        if r is None:
            return {}
        return r.decision_variables

    def describe(self) -> dict:
        """返回问题的结构化描述"""
        return {
            "name": self.config.name,
            "description": self.config.description,
            "objective": self.get_objective_description(),
            "parameters": [
                {"name": p.name, "type": p.type, "is_decision": p.is_decision,
                 "is_irrelevant": p.is_irrelevant, "default": p.default,
                 "min": p.min_value, "max": p.max_value}
                for p in self.get_parameter_definitions()
            ],
            "solver": self.config.solver,
            "config": dict(self.config.parameters),
        }
