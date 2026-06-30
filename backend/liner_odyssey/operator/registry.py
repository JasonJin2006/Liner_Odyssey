"""运算器注册中心"""

import asyncio
import logging
from typing import Optional

from .base import BaseOperator, Decision, OperatorInfo

logger = logging.getLogger(__name__)


class OperatorRegistry:
    """
    运算器注册中心

    管理所有外挂运算器的注册、发现和通信。
    """

    def __init__(self):
        self._operators: dict[str, BaseOperator] = {}
        self._lock = asyncio.Lock()

    async def register(self, operator: BaseOperator) -> bool:
        """注册运算器"""
        async with self._lock:
            name = operator.info.name
            if name in self._operators:
                logger.warning(f"运算器 {name} 已存在，将被覆盖")
            self._operators[name] = operator
            logger.info(f"注册运算器: {name} v{operator.info.version}")
            return True

    async def unregister(self, name: str) -> bool:
        """注销运算器"""
        async with self._lock:
            if name in self._operators:
                op = self._operators.pop(name)
                await op.disconnect()
                logger.info(f"注销运算器: {name}")
                return True
            return False

    async def get_decision(self, operator_name: str, event: dict) -> Optional[Decision]:
        """获取指定运算器的决策"""
        op = self._operators.get(operator_name)
        if not op or not op.is_connected:
            return None
        return await op.on_simulation_event(event)

    async def broadcast_event(self, event: dict) -> list[Decision]:
        """向所有已连接运算器广播事件"""
        decisions = []
        for name, op in self._operators.items():
            if op.is_connected:
                try:
                    decision = await op.on_simulation_event(event)
                    if decision:
                        decisions.append(decision)
                except Exception as e:
                    logger.error(f"运算器 {name} 处理事件失败: {e}", exc_info=True)
        return decisions

    async def broadcast_state(self, state: dict):
        """向所有运算器推送仿真状态"""
        for op in self._operators.values():
            if op.is_connected:
                try:
                    await op.on_state_update(state)
                except Exception as e:
                    logger.error(f"推送状态到 {op.info.name} 失败: {e}")

    async def connect_all(self) -> list[str]:
        """连接所有已注册运算器"""
        connected = []
        for name, op in self._operators.items():
            try:
                if await op.connect():
                    connected.append(name)
            except Exception as e:
                logger.error(f"连接运算器 {name} 失败: {e}")
        logger.info(f"已连接 {len(connected)}/{len(self._operators)} 个运算器")
        return connected

    def get_operator(self, name: str) -> Optional[BaseOperator]:
        """获取运算器"""
        return self._operators.get(name)

    def list_operators(self) -> list[dict]:
        """列出所有注册的运算器"""
        return [op.to_dict() for op in self._operators.values()]

    @property
    def count(self) -> int:
        return len(self._operators)
