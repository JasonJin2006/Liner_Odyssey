"""
集成测试：Bunker + FuelConsumption + Cost 的联动
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

import pytest
from liner_odyssey.domain.bunker import BunkerTank, BunkerManagement, FuelType
from liner_odyssey.domain.vessel import Vessel, VesselType, VesselStatus
from liner_odyssey.domain.cost import CostCalculator, CostBreakdown


class TestBunkerCostIntegration:
    """Bunker + Cost 集成测试"""

    def test_voyage_bunker_consumption_and_cost(self):
        """场景 3: 船舶从满载燃油出发，模拟航段油耗消耗，计算总燃油成本"""
        # 1. 创建船舶
        vessel = Vessel(
            imo="IMO5555555", name="Fuel Tester",
            vessel_type=VesselType.FEEDER, capacity_teu=2000,
            capacity_ton=30000, length_m=200, beam_m=30, draft_m=10,
            design_speed_knots=18, max_speed_knots=21, min_speed_knots=10,
            fuel_consumption_at_design=60,
            fuel_consumption_at_berth=5,
            fuel_consumption_at_idle=3,
        )

        # 2. 创建油舱（满油出发）
        tank = BunkerTank(
            fuel_type=FuelType.VLSFO,
            capacity_tons=500,
            current_level_tons=500,
            min_operating_level=50,
        )
        mgmt = BunkerManagement(vessel_imo="IMO5555555", tanks=[tank])
        assert mgmt.total_fuel_onboard() == 500

        # 3. 模拟第一段航程：600nm @ 16 kn
        seg1_dist = 600
        seg1_speed = 16

        # 计算油耗
        daily_cons = vessel.fuel_consumption_at_speed(seg1_speed)
        hours1 = seg1_dist / seg1_speed
        cons1 = daily_cons * hours1 / 24
        tank.consume(cons1)

        fuel_after_leg1 = mgmt.total_fuel_onboard()
        assert fuel_after_leg1 < 500  # 消耗了一些
        assert fuel_after_leg1 > 50   # 安全余量

        # 4. 模拟第二段航程：200nm @ 14 kn（慢速进港）
        seg2_dist = 200
        seg2_speed = 14
        daily_cons2 = vessel.fuel_consumption_at_speed(seg2_speed)
        hours2 = seg2_dist / seg2_speed
        cons2 = daily_cons2 * hours2 / 24
        tank.consume(cons2)

        fuel_final = mgmt.total_fuel_onboard()
        assert mgmt.can_reach_next_port(100, 10, vessel.fuel_consumption_at_speed)

        # 5. 计算燃油成本
        price_per_ton = 600
        total_consumed = 500 - fuel_final
        fuel_cost = total_consumed * price_per_ton

        # 用 CostCalculator 验证
        calc_cons_func = lambda s: vessel.fuel_consumption_at_speed(s)
        calc_cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=seg1_dist + seg2_dist,
            speed_knots=15,  # 平均航速
            consumption_func=calc_cons_func,
            fuel_price_per_ton=price_per_ton,
        )
        # 手动估算的成本应接近 CostCalculator 的计算
        # CostCalculator 有 10% buffer，所以会比实际略高
        assert calc_cost > 0
        assert fuel_cost < calc_cost  # 因为 cost calc 有 buffer

    def test_full_voyage_cost_breakdown(self):
        """场景 4: 完整的航次成本核算"""
        vessel = Vessel(
            imo="IMO6666666", name="Cost Tester",
            vessel_type=VesselType.PANAMAX, capacity_teu=8000,
            capacity_ton=100000, length_m=300, beam_m=40, draft_m=13,
            design_speed_knots=20, max_speed_knots=23, min_speed_knots=12,
            fuel_consumption_at_design=100,
            fuel_consumption_at_berth=8,
            fuel_consumption_at_idle=4,
        )

        # 航次参数
        voyage_days = 30
        distance_nm = 8000
        speed = 18
        moves = 5000
        port_hours = 120
        fuel_price = 550
        charter_rate = 20000

        breakdown = CostCalculator.calculate_voyage_cost_breakdown(
            voyage_days=voyage_days,
            distance_nm=distance_nm,
            speed_knots=speed,
            moves_count=moves,
            port_hours=port_hours,
            fuel_price=fuel_price,
            charter_rate=charter_rate,
            consumption_func=lambda s: vessel.fuel_consumption_at_speed(s),
        )

        assert isinstance(breakdown, CostBreakdown)
        assert breakdown.bunker_cost > 0
        assert breakdown.port_charges > 0
        assert breakdown.charter_hire == charter_rate * voyage_days
        assert breakdown.vessel_operating == voyage_days * 5000
        assert breakdown.total_voyage_cost > 0
        assert breakdown.total_fixed_cost > 0
        assert breakdown.total_cost > 0

        # 验证默认费率可覆盖
        breakdown_custom = CostCalculator.calculate_voyage_cost_breakdown(
            voyage_days=voyage_days,
            distance_nm=distance_nm,
            speed_knots=speed,
            moves_count=moves,
            port_hours=port_hours,
            fuel_price=fuel_price,
            charter_rate=charter_rate,
            consumption_func=lambda s: vessel.fuel_consumption_at_speed(s),
            daily_operating_rate=6000.0,
            daily_insurance_rate=2500.0,
        )
        assert breakdown_custom.vessel_operating == voyage_days * 6000
        assert breakdown_custom.insurance == voyage_days * 2500
