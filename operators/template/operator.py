"""
模板运算器实现

展示运算器如何与仿真核心交互：
1. 接收仿真事件
2. 分析数据并作出决策
3. 提交决策回仿真核心
"""

import logging
from typing import Optional

from backend.liner_odyssey.operator.base import BaseOperator, OperatorInfo, Decision

logger = logging.getLogger(__name__)


class TemplateOperator(BaseOperator):
    """模板运算器示例"""

    def __init__(self, info: OperatorInfo):
        super().__init__(info)
        self._event_count = 0

    async def initialize(self) -> bool:
        logger.info(f"初始化运算器: {self.info.name}")
        return True

    async def on_simulation_event(self, event: dict) -> Optional[Decision]:
        """处理仿真事件"""
        self._event_count += 1
        event_type = event.get("type", "")

        logger.debug(f"收到事件 [{self._event_count}]: {event_type}")

        # 示例：船舶到港时检查是否需要加油
        if event_type == "VESSEL_ARRIVE":
            return self._check_bunker_decision(event)

        return None

    async def on_state_update(self, state: dict):
        """接收仿真状态更新"""
        sim_time = state.get("sim_time", {})
        hours = sim_time.get("hours", 0)
        logger.debug(f"仿真时间: {hours:.1f} 小时")

    def _check_bunker_decision(self, event: dict) -> Optional[Decision]:
        """检查是否需要加油（示例逻辑）"""
        data = event.get("data", {})
        vessel_name = data.get("vessel_name", "")

        # 示例逻辑：每次到港都建议加油
        return Decision(
            operator_name=self.info.name,
            decision_type="bunker_refill",
            target_id=data.get("vessel_imo", ""),
            value={"fuel_type": "VLSFO", "amount_tons": 500},
            confidence=0.8,
            metadata={"vessel_name": vessel_name},
        )
