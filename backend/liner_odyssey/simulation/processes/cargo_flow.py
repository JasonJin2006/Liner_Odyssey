"""货物流仿真进程"""

import simpy
import logging
import random

from ...domain.cargo import Cargo, Booking, BookingStatus
from ...domain.slot import SlotPool, Slot, SlotCategory, SlotStatus
from ..events import EventBus, EventType, SimulationEvent

logger = logging.getLogger(__name__)


def cargo_flow_process(
    env: simpy.Environment,
    event_bus: EventBus,
    slot_pool: SlotPool,
    vessel_imo: str = "",
    port_code: str = "",
):
    """
    货物流仿真进程

    模拟订舱、舱位分配、装货卸货流程。
    在每个周期中按一定比例模拟已订舱货物的实际装船和卸船，
    发出 CARGO_LOADED / CARGO_DISCHARGED 事件供指标采集。
    """
    logger.info(f"货物流进程启动: 航线 {slot_pool.route_id}")

    while True:
        yield env.timeout(6)  # 每 6 小时检查一次

        util_rate = slot_pool.utilization_rate

        # ---- 高利用率预警 ----
        if util_rate > 0.85:
            event_bus.emit_sync(SimulationEvent(
                type=EventType.SLOT_OVERBOOKING,
                timestamp=env.now,
                source="cargo_flow",
                data={
                    "route_id": slot_pool.route_id,
                    "voyage_id": slot_pool.voyage_id,
                    "utilization": util_rate,
                    "available_teu": slot_pool.available_teu,
                },
            ))

        if util_rate > 0.95:
            logger.warning(
                f"[{slot_pool.route_id}/{slot_pool.voyage_id}] "
                f"舱位紧张: {util_rate:.1%}"
            )

        # ---- 模拟货物装卸（只要有舱位容量就产生货流） ----
        base_teu = slot_pool.total_capacity_teu * 0.7  # 按 70% 平均装载率
        if base_teu > 0 and port_code:
            # 随机模拟装卸量（按泊松分布，防止每周期固定量）
            load_teu = max(0, base_teu * 0.1 + random.gauss(0, base_teu * 0.03))
            discharge_teu = max(0, base_teu * 0.1 + random.gauss(0, base_teu * 0.03))

            if load_teu > 1:
                event_bus.emit_sync(SimulationEvent(
                    type=EventType.CARGO_LOADED,
                    timestamp=env.now,
                    source="cargo_flow",
                    data={
                        "vessel_imo": vessel_imo,
                        "route_id": slot_pool.route_id,
                        "port_code": port_code,
                        "teu": round(load_teu, 1),
                    },
                ))

            if discharge_teu > 1:
                event_bus.emit_sync(SimulationEvent(
                    type=EventType.CARGO_DISCHARGED,
                    timestamp=env.now,
                    source="cargo_flow",
                    data={
                        "vessel_imo": vessel_imo,
                        "route_id": slot_pool.route_id,
                        "port_code": port_code,
                        "teu": round(discharge_teu, 1),
                    },
                ))
