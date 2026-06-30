"""舱位管理仿真进程

管理舱位预订、分配和超售策略。
"""

import simpy
import logging
import math
import random
from typing import Optional

from ...domain.slot import SlotPool, SlotStatus, SlotCategory
from ..events import EventBus, EventType, SimulationEvent

logger = logging.getLogger(__name__)


def slot_management_process(
    env: simpy.Environment,
    event_bus: EventBus,
    slot_pool: SlotPool,
    vessel_imo: str,
    route_id: str,
):
    """
    舱位管理仿真进程

    模拟航线上舱位的预订、释放和超售管理。
    每个航次开始前开放预订，逐步接受订舱，直至满载或超售。
    """
    booking_window_days = 14        # 提前 14 天开放预订
    overbooking_rate = 1.05         # 5% 超售率
    no_show_rate = 0.03             # 3% 未履约率

    while True:
        # 假设每 7 天为一个预订周期
        yield env.timeout(24 * 7)

        # 重置舱位池
        effective_capacity = int(slot_pool.total_capacity_teu * overbooking_rate)
        booked_count = 0
        no_show_count = 0

        logger.info(f"[SlotManagement] 开始预订周期: 舱位 {booked_count}/{effective_capacity}")

        event_bus.emit_sync(SimulationEvent(
            type=EventType.SLOT_RELEASE,
            timestamp=env.now,
            source="slot_management",
            data={
                "vessel_imo": vessel_imo,
                "route_id": route_id,
                "available_slots": slot_pool.total_capacity_teu,
                "effective_capacity": effective_capacity,
            },
        ))

        # 模拟预订过程
        booking_period_hours = booking_window_days * 24
        current_bookings = 0

        while current_bookings < effective_capacity and booking_period_hours > 0:
            # 每 6 小时随机来一批订舱
            yield env.timeout(6)

            # 随机订舱量 (泊松分布模拟，lambda=30)
            # random 模块没有 poisson，使用 Knuth 算法实现
            L = math.exp(-30)
            k = 0
            p = 1.0
            while p > L:
                k += 1
                p *= random.random()
            new_bookings = min(
                k - 1,
                effective_capacity - current_bookings,
            )

            if new_bookings > 0:
                current_bookings += new_bookings
                booked_count += new_bookings

                event_bus.emit_sync(SimulationEvent(
                    type=EventType.SLOT_BOOK,
                    timestamp=env.now,
                    source="slot_management",
                    data={
                        "vessel_imo": vessel_imo,
                        "booked": new_bookings,
                        "total_booked": current_bookings,
                        "utilization": round(current_bookings / slot_pool.total_capacity_teu * 100, 1),
                    },
                ))

                logger.info(
                    f"[SlotManagement] 新增 {new_bookings} TEU 订舱, "
                    f"累计 {current_bookings}/{effective_capacity} "
                    f"({current_bookings/slot_pool.total_capacity_teu*100:.1f}%)"
                )

            booking_period_hours -= 6

            # 如果接近满载，触发超售检查
            if current_bookings > slot_pool.total_capacity_teu:
                overbooked = current_bookings - slot_pool.total_capacity_teu
                event_bus.emit_sync(SimulationEvent(
                    type=EventType.SLOT_OVERBOOK,
                    timestamp=env.now,
                    source="slot_management",
                    data={
                        "vessel_imo": vessel_imo,
                        "overbooked_teu": overbooked,
                        "overbooking_rate": round(overbooked / slot_pool.total_capacity_teu * 100, 1),
                    },
                ))
                logger.warning(f"[SlotManagement] 超售 {overbooked} TEU!")

        # 预订窗口关闭，模拟未履约
        no_show_count = int(booked_count * no_show_rate)
        actual_load = booked_count - no_show_count

        event_bus.emit_sync(SimulationEvent(
            type=EventType.SLOT_CLOSE,
            timestamp=env.now,
            source="slot_management",
            data={
                "vessel_imo": vessel_imo,
                "total_booked": booked_count,
                "no_show": no_show_count,
                "actual_load": actual_load,
                "utilization": round(actual_load / slot_pool.total_capacity_teu * 100, 1),
            },
        ))

        logger.info(
            f"[SlotManagement] 周期结束: 订舱 {booked_count}, "
            f"未履约 {no_show_count}, 实际装载 {actual_load} TEU"
        )
