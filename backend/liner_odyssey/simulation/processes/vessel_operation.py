"""船舶运营仿真进程"""

import simpy
import logging

from ...domain.vessel import Vessel, VesselStatus, Voyage
from ...domain.port import Port
from ...domain.route import Route
from ..events import EventBus, EventType, SimulationEvent

logger = logging.getLogger(__name__)


def vessel_operation_process(
    env: simpy.Environment,
    event_bus: EventBus,
    vessel: Vessel,
    route: Route,
    ports: dict[str, Port],
    loading_ratio: float = 0.7,
):
    """
    船舶运营仿真进程

    模拟一条船舶在指定航线上循环航行的全过程。
    航速通过 vessel.get_speed_for_leg() 动态获取，支持按航段设置不同航速。

    Args:
        loading_ratio: 默认装载率（0.0-1.0）。
            未来应由 slot_management 流程的输出动态驱动。
    """
    port_sequence = route.rotation
    leg_index = 0
    voyage_count = 0

    while True:
        # 获取当前航段的起运港和目的港
        origin_port_code = port_sequence[leg_index]
        dest_port_code = port_sequence[(leg_index + 1) % len(port_sequence)]
        origin_port = ports.get(origin_port_code)
        dest_port = ports.get(dest_port_code)

        if not origin_port or not dest_port:
            logger.error(f"找不到港口: {origin_port_code} 或 {dest_port_code}")
            break

        # 查找航段
        leg = None
        for l in route.legs:
            if l.origin_port == origin_port_code and l.destination_port == dest_port_code:
                leg = l
                break

        if not leg:
            logger.error(f"找不到航段: {origin_port_code} -> {dest_port_code}")
            break

        # ---- 在港状态 ----
        vessel.status = VesselStatus.IN_PORT
        vessel.current_port_code = origin_port_code
        vessel.current_lat = origin_port.latitude
        vessel.current_lon = origin_port.longitude
        vessel.current_speed = 0.0

        # 计算在港时间（装卸）
        # TODO: 装载率应来源于 slot_management 的实际预订结果
        moves_to_load = int(vessel.capacity_teu * loading_ratio)
        moves_to_discharge = int(vessel.capacity_teu * loading_ratio)
        total_moves = moves_to_load + moves_to_discharge
        handling_hours = origin_port.calculate_handling_time(total_moves)
        port_stay_hours = max(handling_hours, 12.0)  # 最少 12 小时

        logger.info(f"[{vessel.name}] 抵达 {origin_port.name}，停留 {port_stay_hours:.1f} 小时")

        # 发出到港事件
        event_bus.emit_sync(SimulationEvent(
            type=EventType.VESSEL_ARRIVE,
            timestamp=env.now,
            source="vessel_operation",
            data={
                "vessel_imo": vessel.imo,
                "vessel_name": vessel.name,
                "port_code": origin_port_code,
                "port_name": origin_port.name,
                "stay_hours": port_stay_hours,
            },
        ))

        # 等待装卸
        yield env.timeout(port_stay_hours)

        # 发出离港事件
        event_bus.emit_sync(SimulationEvent(
            type=EventType.VESSEL_DEPART,
            timestamp=env.now,
            source="vessel_operation",
            data={
                "vessel_imo": vessel.imo,
                "vessel_name": vessel.name,
                "port_code": origin_port_code,
                "destination_port": dest_port_code,
                "leg_distance_nm": leg.distance_nm,
            },
        ))

        # ---- 海上航行 ----
        vessel.status = VesselStatus.AT_SEA
        vessel.current_port_code = None

        # 获取本航段实际航速（按策略获取，包含默认值 18.0）
        leg_speed = vessel.get_speed_for_leg(leg_index)
        vessel.current_speed = leg_speed

        # 发出航速变化事件
        event_bus.emit_sync(SimulationEvent(
            type=EventType.VESSEL_SPEED_CHANGE,
            timestamp=env.now,
            source="vessel_operation",
            data={
                "vessel_imo": vessel.imo,
                "vessel_name": vessel.name,
                "leg_index": leg_index,
                "origin_port": origin_port_code,
                "destination_port": dest_port_code,
                "speed_knots": leg_speed,
            },
        ))

        # 航行时间
        transit_hours = leg.actual_transit_time(leg_speed)
        logger.info(f"[{vessel.name}] 驶往 {dest_port.name}，航速 {leg_speed:.1f} 节，航程 {transit_hours:.1f} 小时")

        # 线性插值更新位置
        steps = max(1, int(transit_hours / 0.5))  # 每 0.5 小时更新一次
        for i in range(steps):
            ratio = (i + 1) / steps
            lat = origin_port.latitude + (dest_port.latitude - origin_port.latitude) * ratio
            lon = origin_port.longitude + (dest_port.longitude - origin_port.longitude) * ratio
            vessel.current_lat = lat
            vessel.current_lon = lon

            # 发出在航事件
            event_bus.emit_sync(SimulationEvent(
                type=EventType.VESSEL_AT_SEA,
                timestamp=env.now,
                source="vessel_operation",
                data={
                    "vessel_imo": vessel.imo,
                    "vessel_name": vessel.name,
                    "latitude": lat,
                    "longitude": lon,
                    "speed": leg_speed,
                    "leg_progress": ratio,
                },
            ))

            yield env.timeout(0.5)

        # 更新航行统计
        vessel.total_distance_nm += leg.distance_nm

        # 移到下一个航段
        leg_index = (leg_index + 1) % len(port_sequence)
        if leg_index == 0:  # 完成一个完整往返
            voyage_count += 1
            vessel.total_voyages = voyage_count
            vessel.status = VesselStatus.IN_SERVICE
            logger.info(f"[{vessel.name}] 完成第 {voyage_count} 个往返航次")
