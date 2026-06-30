"""集成校验：Bunker + Speed + Cost 燃油-航速-成本联动

验证航速策略 → 油耗 → 燃油成本 → 完整航次成本的链式计算。
"""

import pytest
from datetime import datetime

from backend.liner_odyssey.domain.vessel import Vessel, VesselType
from backend.liner_odyssey.domain.bunker import (
    BunkerManagement, BunkerTank, BunkerPrice, FuelType,
)
from backend.liner_odyssey.domain.cost import CostCalculator, CostBreakdown


# ---------------------------------------------------------------------------
# 基础数据
# ---------------------------------------------------------------------------
_VESSEL_KWARGS = dict(
    imo="IMO5551234",
    name="Fuel Saver",
    vessel_type=VesselType.NEW_PANAMAX,
    capacity_teu=14000.0, capacity_ton=160000.0,
    length_m=366.0, beam_m=48.2, draft_m=15.5,
    design_speed_knots=22.0, max_speed_knots=25.0, min_speed_knots=10.0,
    fuel_consumption_at_design=180.0,
    fuel_consumption_at_berth=20.0,
    fuel_consumption_at_idle=8.0,
    total_slots=14000,
    status="IN_PORT",
)


@pytest.fixture
def vessel():
    return Vessel(**_VESSEL_KWARGS)


@pytest.fixture
def bunker_mgmt():
    tank = BunkerTank(
        fuel_type=FuelType.VLSFO,
        capacity_tons=5000.0,
        current_level_tons=4000.0,
        min_operating_level=500.0,
    )
    return BunkerManagement(vessel_imo="IMO5551234", tanks=[tank])


@pytest.fixture
def fuel_price():
    return BunkerPrice(
        port_code="SGSIN",
        fuel_type=FuelType.VLSFO,
        price_per_ton=550.0,
        updated_at=datetime(2026, 7, 1),
    )


class TestSpeedFuelCostChain:
    """航速 → 油耗 → 燃油成本 → 航次成本 链路"""

    def _total_voyage_fuel(self, vessel, distance_nm: float, speed_knots: float) -> float:
        """计算整段航程总油耗（吨）"""
        daily_consumption = vessel.fuel_consumption_at_speed(speed_knots)
        hours = vessel.transit_time_hours(distance_nm, speed_knots)
        days = hours / 24
        return daily_consumption * days

    def test_speed_up_fuel_up(self, vessel):
        """验证：航速提高 → 油耗非线性增加（立方定律）"""
        slow_fuel = self._total_voyage_fuel(vessel, 5000, 15.0)
        fast_fuel = self._total_voyage_fuel(vessel, 5000, 20.0)

        # 15节 vs 20节：(20/15)^3 = 2.37 倍日油耗，但时间缩短为 15/20 = 0.75
        # 总油耗比 = (20/15)^3 * (15/20) = (20/15)^2 ≈ 1.78
        ratio = fast_fuel / slow_fuel
        expected_ratio = (20 / 15) ** 2  # ~1.78
        assert ratio == pytest.approx(expected_ratio, rel=0.05)

    def test_slow_steaming_saves_fuel(self, vessel):
        """验证：减速航行节油效果显著"""
        normal_fuel = self._total_voyage_fuel(vessel, 5000, 22.0)  # 设计航速
        slow_fuel = self._total_voyage_fuel(vessel, 5000, 16.0)    # 减速

        # (16/22)^3 * (22/16) = (16/22)^2 ≈ 0.53
        ratio = slow_fuel / normal_fuel
        expected_ratio = (16 / 22) ** 2
        assert ratio == pytest.approx(expected_ratio, rel=0.05)

    def test_set_speed_affects_consumption(self, vessel):
        """航速策略设定 → 油耗变化"""
        vessel.set_speed_for_leg(0, 18.0)
        vessel.set_speed_for_leg(1, 20.0)

        leg0_speed = vessel.get_speed_for_leg(0)
        leg1_speed = vessel.get_speed_for_leg(1)

        cons0 = vessel.fuel_consumption_at_speed(leg0_speed)
        cons1 = vessel.fuel_consumption_at_speed(leg1_speed)

        # 20节油耗 > 18节油耗
        assert cons1 > cons0

    def test_speed_clamping(self, vessel):
        """航速钳位生效：超高速和超低速被限制"""
        vessel.set_speed_for_leg(0, 5.0)   # 低于 min_speed
        vessel.set_speed_for_leg(1, 30.0)  # 高于 max_speed

        assert vessel.get_speed_for_leg(0) == 10.0   # 钳位到 min
        assert vessel.get_speed_for_leg(1) == 25.0   # 钳位到 max

    def test_bunker_fuel_to_cost(self, vessel, bunker_mgmt, fuel_price):
        """油耗 → 燃油成本 → 航次总成本 链式计算"""
        distance = 5800  # Singapore → Rotterdam
        speed = 18.0

        # 1) 船舶油耗
        daily_consumption = vessel.fuel_consumption_at_speed(speed)
        hours = vessel.transit_time_hours(distance, speed)
        needed = daily_consumption * hours / 24

        assert needed > 0
        assert daily_consumption > 0

        # 2) 燃油管理：能否到达
        reachable = bunker_mgmt.can_reach_next_port(
            distance, speed, vessel.fuel_consumption_at_speed
        )
        assert reachable

        # 3) 燃油成本
        bunker_cost = CostCalculator.calculate_voyage_bunker_cost(
            distance, speed, vessel.fuel_consumption_at_speed,
            fuel_price.price_per_ton,
        )
        assert bunker_cost > 0

        # 4) 完整航次成本
        voyage_days = hours / 24 * 2  # 往返
        breakdown = CostCalculator.calculate_voyage_cost_breakdown(
            voyage_days=voyage_days,
            distance_nm=distance,
            speed_knots=speed,
            moves_count=2000,
            port_hours=48,
            fuel_price=fuel_price.price_per_ton,
            charter_rate=0,
            consumption_func=vessel.fuel_consumption_at_speed,
            daily_operating_rate=6000.0,
            daily_insurance_rate=2500.0,
            daily_overhead_rate=1200.0,
        )
        assert isinstance(breakdown, CostBreakdown)
        assert breakdown.bunker_cost == pytest.approx(bunker_cost, rel=0.01)
        assert breakdown.vessel_operating > 0
        assert breakdown.insurance > 0
        assert breakdown.overhead > 0
        assert breakdown.total_cost > breakdown.bunker_cost

    def test_bunkering_decision_cascade(self, vessel, bunker_mgmt, fuel_price):
        """加油决策联动：低油位 → 推荐加油港口 → 加油后状态更新"""
        # 模拟低油位
        bunker_mgmt.tanks[0].current_level_tons = 1000.0

        prices = [
            fuel_price,
            BunkerPrice(port_code="CNYTN", fuel_type=FuelType.VLSFO,
                        price_per_ton=600.0, updated_at=datetime.now()),
        ]
        advice = bunker_mgmt.bunkering_decision(prices)
        assert len(advice) > 0
        # 应推荐最便宜的 SGSIN (550)
        assert advice[0]["recommended_port"] == "SGSIN"

        # 加满
        added = bunker_mgmt.tanks[0].refill(4000.0)
        assert added > 0
        assert bunker_mgmt.tanks[0].fill_ratio > 0.9

    def test_default_cost_rates_used(self, vessel):
        """默认费率在未提供自定义时生效"""
        dist, speed = 1000, 18.0
        hours = vessel.transit_time_hours(dist, speed)

        breakdown = CostCalculator.calculate_voyage_cost_breakdown(
            voyage_days=hours / 24,
            distance_nm=dist,
            speed_knots=speed,
            moves_count=500,
            port_hours=12,
            fuel_price=550.0,
            charter_rate=0,
            consumption_func=vessel.fuel_consumption_at_speed,
        )
        # 使用默认费率 5000/2000/1000 每天
        days = hours / 24
        assert breakdown.vessel_operating == pytest.approx(days * 5000.0)
        assert breakdown.insurance == pytest.approx(days * 2000.0)
        assert breakdown.overhead == pytest.approx(days * 1000.0)
