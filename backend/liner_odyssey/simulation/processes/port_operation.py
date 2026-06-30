"""港口操作仿真进程"""

import random
import simpy
import logging

from ...domain.port import Port, Berth
from ..events import EventBus, EventType, SimulationEvent

logger = logging.getLogger(__name__)


def port_operation_process(
    env: simpy.Environment,
    event_bus: EventBus,
    port: Port,
):
    """
    港口操作仿真进程

    模拟港口泊位调度和装卸操作。
    """
    logger.info(f"港口进程启动: {port.name}")

    while True:
        # 定期更新拥堵系数（模拟拥堵的动态变化）
        yield env.timeout(24)  # 每天更新一次

        # 模拟拥堵系数的随机波动
        old_factor = port.congestion_factor
        drift = random.uniform(-0.1, 0.1)
        port.congestion_factor = max(1.0, min(2.0, port.congestion_factor + drift))

        if abs(port.congestion_factor - old_factor) > 0.05:
            event_bus.emit_sync(SimulationEvent(
                type=EventType.PORT_CONGESTION_CHANGE,
                timestamp=env.now,
                source="port_operation",
                data={
                    "port_code": port.code,
                    "port_name": port.name,
                    "congestion_factor": port.congestion_factor,
                    "effective_moves_per_hour": port.effective_moves_per_hour(),
                },
            ))

            if port.congestion_factor > 1.5:
                logger.debug(f"[{port.name}] 严重拥堵，系数: {port.congestion_factor:.2f}")
