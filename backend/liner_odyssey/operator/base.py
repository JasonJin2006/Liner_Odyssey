"""运算器基类"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class OperatorInfo:
    """运算器注册信息"""
    name: str
    version: str
    description: str = ""
    operator_type: str = ""       # "route_optimizer", "revenue_manager", etc.
    capabilities: list[str] = field(default_factory=list)
    endpoint: str = ""            # gRPC 端点


@dataclass
class Decision:
    """运算器决策"""
    operator_name: str
    decision_type: str            # "speed_adjustment", "slot_allocation", etc.
    target_id: str                # 目标对象 ID
    value: Any                    # 决策值
    confidence: float = 1.0       # 置信度
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)


class BaseOperator(ABC):
    """运算器基类——所有外挂运算器都继承此类"""

    def __init__(self, info: OperatorInfo):
        self.info = info
        self._is_connected = False
        self._simulation_state: dict = {}

    @abstractmethod
    async def initialize(self) -> bool:
        """初始化运算器"""
        ...

    @abstractmethod
    async def on_simulation_event(self, event: dict) -> Optional[Decision]:
        """
        处理仿真的事件通知

        Args:
            event: 标准化的事件字典

        Returns:
            如果有决策要提交，返回 Decision；否则返回 None
        """
        ...

    @abstractmethod
    async def on_state_update(self, state: dict):
        """
        接收仿真状态更新
        """
        ...

    async def connect(self) -> bool:
        """连接到仿真核心"""
        self._is_connected = True
        return True

    async def disconnect(self):
        """断开连接"""
        self._is_connected = False

    @property
    def is_connected(self) -> bool:
        return self._is_connected

    def to_dict(self) -> dict:
        return {
            "name": self.info.name,
            "version": self.info.version,
            "type": self.info.operator_type,
            "capabilities": self.info.capabilities,
            "connected": self._is_connected,
        }
