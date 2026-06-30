"""突发事件仿真进程

模拟对航运运营产生影响的各种突发事件：天气、罢工、拥堵、疫情等。
"""

import simpy
import logging
import random
from dataclasses import dataclass, field
from typing import Optional

from ...domain.port import Port
from ...domain.route import Route
from ..events import EventBus, EventType, SimulationEvent

logger = logging.getLogger(__name__)


@dataclass
class DisruptionEvent:
    """突发事件定义"""
    id: str
    type: str                   # weather / strike / congestion / pandemic / canal_blockage
    name: str
    description: str = ""
    affected_ports: list[str] = field(default_factory=list)
    affected_routes: list[str] = field(default_factory=list)
    severity: float = 1.0       # 严重程度系数 (1.0=正常, 2.0=双倍影响)
    duration_days: float = 7.0  # 持续时间（天）
    probability: float = 0.01   # 每周发生概率
    is_active: bool = False

    def apply_to_port(self, port: Port):
        """对港口应用突发影响"""
        port.congestion_factor *= self.severity

    def remove_from_port(self, port: Port):
        """移除突发影响"""
        port.congestion_factor /= self.severity


# 预设突发事件场景
DEFAULT_DISRUPTIONS = [
    DisruptionEvent(
        id="D001", type="weather", name="台风季 - 东亚",
        description="夏季台风影响东亚主要港口运营",
        affected_ports=["CNSHA", "CNNGB", "CNSZX", "CNQDG", "KRPUS", "JPYOK"],
        severity=1.3, duration_days=14, probability=0.08,
    ),
    DisruptionEvent(
        id="D002", type="weather", name="冬季风暴 - 北欧",
        description="冬季风暴影响北欧港口",
        affected_ports=["NLRTM", "DEHAM", "FRLEH"],
        severity=1.2, duration_days=7, probability=0.06,
    ),
    DisruptionEvent(
        id="D003", type="congestion", name="美西港口拥堵",
        description="洛杉矶/长滩港拥堵加剧",
        affected_ports=["USLAX", "USLGB"],
        severity=1.5, duration_days=30, probability=0.04,
    ),
    DisruptionEvent(
        id="D004", type="strike", name="码头工人罢工",
        description="码头工人劳资谈判陷入僵局",
        affected_ports=["USNYC", "USSAV"],
        severity=2.0, duration_days=14, probability=0.02,
    ),
    DisruptionEvent(
        id="D005", type="congestion", name="新加坡港拥堵",
        description="东南亚转运量激增导致新加坡港拥堵",
        affected_ports=["SGSIN"],
        severity=1.4, duration_days=21, probability=0.05,
    ),
    DisruptionEvent(
        id="D006", type="canal_blockage", name="巴拿马运河限行",
        description="干旱导致巴拿马运河吃水限制",
        affected_routes=["PE1"],
        severity=1.3, duration_days=60, probability=0.03,
    ),
    DisruptionEvent(
        id="D007", type="weather", name="台风季 - 东南亚",
        description="台风影响东南亚港口",
        affected_ports=["SGSIN", "MYTPP", "IDJKT"],
        severity=1.2, duration_days=10, probability=0.07,
    ),
    DisruptionEvent(
        id="D008", type="congestion", name="南美港口拥堵",
        description="桑托斯港季节性拥堵",
        affected_ports=["BRSSZ"],
        severity=1.3, duration_days=20, probability=0.04,
    ),
]


def disruption_process(
    env: simpy.Environment,
    event_bus: EventBus,
    ports: dict[str, Port],
    routes: dict[str, Route],
    disruptions: Optional[list[DisruptionEvent]] = None,
):
    """
    突发事件仿真进程

    按概率触发预设的突发事件，影响港口效率和航线运营。
    """
    if disruptions is None:
        disruptions = DEFAULT_DISRUPTIONS

    while True:
        yield env.timeout(24 * 7)  # 每周检查

        for disruption in disruptions:
            if disruption.is_active:
                # 检查是否到期
                if env.now >= disruption._end_time:
                    disruption.is_active = False
                    # 恢复影响
                    for port_code in disruption.affected_ports:
                        port = ports.get(port_code)
                        if port:
                            disruption.remove_from_port(port)

                    for route_id in disruption.affected_routes:
                        route = routes.get(route_id)
                        if route:
                            logger.info(
                                f"[Disruption] 航线 {route.name}({route_id}) 恢复正常运营"
                            )

                    event_bus.emit_sync(SimulationEvent(
                        type=EventType.DISRUPTION_END,
                        timestamp=env.now,
                        source="disruption",
                        data={
                            "disruption_id": disruption.id,
                            "name": disruption.name,
                            "type": disruption.type,
                        },
                    ))
                    logger.info(f"[Disruption] {disruption.name} 已结束")

            elif random.random() < disruption.probability:
                # 触发事件
                disruption.is_active = True
                disruption._end_time = env.now + disruption.duration_days * 24

                # 应用影响
                for port_code in disruption.affected_ports:
                    port = ports.get(port_code)
                    if port:
                        disruption.apply_to_port(port)

                event_bus.emit_sync(SimulationEvent(
                    type=EventType.DISRUPTION_START,
                    timestamp=env.now,
                    source="disruption",
                    data={
                        "disruption_id": disruption.id,
                        "name": disruption.name,
                        "type": disruption.type,
                        "severity": disruption.severity,
                        "duration_days": disruption.duration_days,
                        "affected_ports": disruption.affected_ports,
                        "affected_routes": disruption.affected_routes,
                    },
                ))
                logger.warning(
                    f"[Disruption] 触发: {disruption.name} "
                    f"(持续 {disruption.duration_days:.0f} 天, "
                    f"严重度 x{disruption.severity})"
                )
