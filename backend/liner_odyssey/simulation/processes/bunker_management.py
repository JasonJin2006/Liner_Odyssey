"""燃油管理仿真进程

模拟船舶加油决策、油耗计算和燃油价格波动。
"""

import simpy
import logging
import random

from ...domain.vessel import Vessel
from ...domain.port import Port
from ..events import EventBus, EventType, SimulationEvent

logger = logging.getLogger(__name__)


class BunkerManager:
    """燃油管理器 - 跟踪单船的燃油状态"""

    def __init__(self, initial_fuel_tons: float, tank_capacity_tons: float):
        self.current_fuel_tons = initial_fuel_tons
        self.tank_capacity_tons = tank_capacity_tons
        self.total_refueled_tons = 0.0
        self.total_fuel_cost = 0.0
        self.refueling_events: list[dict] = []

    @property
    def fuel_level_pct(self) -> float:
        return (self.current_fuel_tons / self.tank_capacity_tons) * 100

    def consume(self, tons: float):
        """消耗燃油"""
        self.current_fuel_tons = max(0, self.current_fuel_tons - tons)

    def refuel(self, tons: float, price_per_ton: float):
        """加油"""
        actual = min(tons, self.tank_capacity_tons - self.current_fuel_tons)
        self.current_fuel_tons += actual
        cost = actual * price_per_ton
        self.total_refueled_tons += actual
        self.total_fuel_cost += cost
        self.refueling_events.append({
            "tons": actual,
            "price_per_ton": price_per_ton,
            "total_cost": cost,
        })
        return actual, cost


# 全球燃油价格数据库（不同港口、不同燃油类型）
FUEL_PRICES: dict[str, dict[str, float]] = {
    "HSFO": {
        "CNSHA": 380.0, "CNNGB": 375.0, "CNSZX": 370.0,
        "SGSIN": 360.0, "KRPUS": 385.0, "JPYOK": 400.0,
        "NLRTM": 390.0, "DEHAM": 395.0, "FRLEH": 385.0,
        "USLAX": 370.0, "USLGB": 365.0, "USNYC": 380.0,
        "AEDXB": 355.0, "GRPIR": 375.0, "BRSSZ": 410.0,
        "ZADUR": 420.0, "MYTPP": 358.0, "IDJKT": 365.0,
    },
    "VLSFO": {
        "CNSHA": 460.0, "CNNGB": 455.0, "CNSZX": 450.0,
        "SGSIN": 440.0, "KRPUS": 465.0, "JPYOK": 480.0,
        "NLRTM": 470.0, "DEHAM": 475.0, "FRLEH": 465.0,
        "USLAX": 450.0, "USLGB": 445.0, "USNYC": 460.0,
        "AEDXB": 435.0, "GRPIR": 455.0, "BRSSZ": 490.0,
        "ZADUR": 500.0,
    },
    "MGO": {
        "CNSHA": 620.0, "SGSIN": 600.0, "NLRTM": 630.0,
        "USLAX": 610.0, "AEDXB": 595.0,
    },
    "LNG": {
        "CNSHA": 800.0, "SGSIN": 780.0, "NLRTM": 810.0,
        "USLAX": 790.0, "AEDXB": 770.0,
    },
}

DEFAULT_FUEL_TYPE = "VLSFO"


def get_fuel_price(port_code: str, fuel_type: str = DEFAULT_FUEL_TYPE) -> float:
    """获取指定港口的燃油价格"""
    port_prices = FUEL_PRICES.get(fuel_type, {})
    price = port_prices.get(port_code)
    if price is None:
        all_prices = list(port_prices.values())
        return sum(all_prices) / len(all_prices) if all_prices else 500.0
    return price


def bunker_management_process(
    env: simpy.Environment,
    event_bus: EventBus,
    vessel: Vessel,
    bunker_manager: BunkerManager,
    ports: dict[str, Port],
):
    """
    燃油管理仿真进程

    使用 SimPy 环境定时轮询方式检查燃油状态和船舶位置，避免异步事件等待。
    """
    safety_margin_hours = 72
    refuel_threshold_pct = 30
    # 用于跟踪上一次检查时记录的港口，避免在一个港口重复加油
    last_port_code: str | None = None

    while True:
        yield env.timeout(1)  # 每小时检查一次

        vessel_port = vessel.current_port_code

        # ---- 在港时检查加油 ----
        if vessel_port and vessel_port != last_port_code:
            last_port_code = vessel_port
            port = ports.get(vessel_port)
            if not port:
                continue

            remaining_hours = bunker_manager.current_fuel_tons / (
                vessel.fuel_consumption_at_design / 24
            ) if vessel.fuel_consumption_at_design > 0 else 0

            fuel_pct = bunker_manager.fuel_level_pct
            fuel_type = DEFAULT_FUEL_TYPE
            price_per_ton = get_fuel_price(vessel_port, fuel_type)

            needs_refuel = False
            reason = ""

            if fuel_pct < refuel_threshold_pct:
                needs_refuel = True
                reason = f"燃油余量低于阈值 ({fuel_pct:.1f}%)"
            elif remaining_hours < safety_margin_hours:
                needs_refuel = True
                reason = f"续航不足安全余量 ({remaining_hours:.1f}h)"

            if needs_refuel:
                target_level = bunker_manager.tank_capacity_tons * 0.9
                refuel_tons = max(0, target_level - bunker_manager.current_fuel_tons)
                actual_tons, cost = bunker_manager.refuel(refuel_tons, price_per_ton)

                event_bus.emit_sync(SimulationEvent(
                    type=EventType.BUNKER_REFUEL,
                    timestamp=env.now,
                    source="bunker_management",
                    data={
                        "vessel_imo": vessel.imo,
                        "port_code": vessel_port,
                        "fuel_type": fuel_type,
                        "price_per_ton": price_per_ton,
                        "refueled_tons": actual_tons,
                        "total_cost": cost,
                        "fuel_level_before": fuel_pct,
                    },
                ))

                logger.info(
                    f"[Bunker] {vessel.name} @ {vessel_port}: 加油 {actual_tons:.0f}t "
                    f"@ ${price_per_ton:.0f}/t, 花费 ${cost:,.0f}"
                )

        # ---- 在航时消耗燃油 ----
        if vessel.current_speed > 0:
            hourly_consumption = (
                vessel.fuel_consumption_at_speed(vessel.current_speed) / 24
            )
            bunker_manager.consume(hourly_consumption)

            # 低油量告警
            if bunker_manager.fuel_level_pct < 10:
                event_bus.emit_sync(SimulationEvent(
                    type=EventType.VESSEL_BUNKER,
                    timestamp=env.now,
                    source="bunker_management",
                    data={
                        "vessel_imo": vessel.imo,
                        "fuel_level_pct": bunker_manager.fuel_level_pct,
                        "remaining_hours": bunker_manager.current_fuel_tons / (
                            hourly_consumption if hourly_consumption > 0 else 1
                        ),
                    },
                ))
        else:
            # 不在港时重置港口记录
            if not vessel_port:
                last_port_code = None
