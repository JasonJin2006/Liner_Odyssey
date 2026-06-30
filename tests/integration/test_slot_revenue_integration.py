"""
集成测试：Slot + Cargo + Booking + Revenue 的舱位收益核算
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

import pytest
from datetime import datetime, timedelta
from liner_odyssey.domain.slot import Slot, SlotPool, SlotCategory, SlotStatus
from liner_odyssey.domain.cargo import Cargo, Booking, CargoType, BookingStatus
from liner_odyssey.domain.revenue import RevenueCalculator, RevenueBreakdown
from liner_odyssey.domain.cost import CostCalculator, CostBreakdown


class TestSlotRevenueIntegration:
    """Slot + Cargo + Revenue 集成测试"""

    def test_slot_booking_to_revenue_flow(self):
        """场景 5: 舱位预订 -> 配船 -> 收入核算的完整流程"""
        # 1. 创建舱位池
        slots = [
            Slot(id="S1", vessel_imo="IMO7777777", voyage_id="AE1-002W",
                 route_id="AE1", origin_port="SHA", destination_port="SIN",
                 category=SlotCategory.STANDARD, teu_capacity=100,
                 base_price=1000, current_price=1200),
            Slot(id="S2", vessel_imo="IMO7777777", voyage_id="AE1-002W",
                 route_id="AE1", origin_port="SHA", destination_port="HAM",
                 category=SlotCategory.PREMIUM, teu_capacity=50,
                 base_price=2500, current_price=3000),
        ]
        pool = SlotPool(
            route_id="AE1", voyage_id="AE1-002W", vessel_imo="IMO7777777",
            total_capacity_teu=150, slots=slots,
        )
        assert pool.available_teu == 150
        assert pool.utilization_rate == 0.0

        # 2. 创建货物和订舱
        now = datetime(2026, 7, 1, 12, 0)
        cargo1 = Cargo(
            id="C001", cargo_type=CargoType.GENERAL, description="Electronics",
            weight_kg=5000, volume_cbm=20, teu_required=1,
            freight_rate_per_teu=1200,
        )
        booking1 = Booking(
            id="B001", cargo=cargo1,
            shipper="ShipperA", consignee="ConsigneeB",
            origin_port="SHA", destination_port="SIN",
            cut_off_time=now + timedelta(days=7),
            earliest_sailing=now + timedelta(days=10),
            latest_arrival=now + timedelta(days=20),
        )

        cargo2 = Cargo(
            id="C002", cargo_type=CargoType.GENERAL, description="Machinery",
            weight_kg=15000, volume_cbm=60, teu_required=2,
            freight_rate_per_teu=2500,
        )
        booking2 = Booking(
            id="B002", cargo=cargo2,
            shipper="ShipperX", consignee="ConsigneeY",
            origin_port="SHA", destination_port="HAM",
            cut_off_time=now + timedelta(days=7),
            earliest_sailing=now + timedelta(days=10),
            latest_arrival=now + timedelta(days=25),
        )

        # 3. 分配舱位
        found_s1 = pool.find_available_slot("SHA", "SIN", teu=100)
        assert found_s1 is not None
        assert pool.allocate_slot(found_s1, "B001", "ShipperA") is True
        assert pool.booked_teu == 100

        found_s2 = pool.find_available_slot("SHA", "HAM", teu=50)
        assert found_s2 is not None
        assert pool.allocate_slot(found_s2, "B002", "ShipperX") is True
        assert pool.booked_teu == 150

        # 4. 验证舱位利用率
        assert pool.utilization_rate == 1.0  # 已全部预订

        # 5. 计算航次收入
        revenue = RevenueCalculator.calculate_voyage_revenue(
            bookings=[booking1, booking2],
            current_bunker_price=600.0,
            base_bunker_price=400.0,
        )
        assert isinstance(revenue, RevenueBreakdown)

        # 运费: C001=1*1200=1200, C002=2*2500=5000 => 6200
        ocean_freight_expected = 1 * 1200 + 2 * 2500
        assert revenue.ocean_freight == pytest.approx(ocean_freight_expected, rel=0.01)

        # THC: 3 TEU * 200 * 2 (origin + destination)
        assert revenue.thc_origin == pytest.approx(3 * 200, rel=0.01)
        assert revenue.thc_destination == pytest.approx(3 * 200, rel=0.01)

        # BAF: (600-400)/400 * 100 * 3 = 150
        assert revenue.bunker_surcharge == pytest.approx(150.0, rel=0.01)

        # 总收入 = 运费 + THC + BAF
        expected_total = ocean_freight_expected + (3 * 200 * 2) + 150
        assert revenue.total_revenue == pytest.approx(expected_total, rel=0.01)

    def test_slot_release_and_rebooking(self):
        """场景 6: 舱位释放后可重新预订"""
        slot = Slot(id="S3", vessel_imo="IMO8888888", voyage_id="VG-001",
                    route_id="VG", origin_port="SHA", destination_port="LGB",
                    category=SlotCategory.STANDARD, teu_capacity=100,
                    base_price=1500, current_price=1800)

        pool = SlotPool(
            route_id="VG", voyage_id="VG-001", vessel_imo="IMO8888888",
            total_capacity_teu=100, slots=[slot],
        )

        # 预订
        assert pool.allocate_slot(slot, "B001", "CustomerA") is True
        assert slot.status == SlotStatus.BOOKED
        assert pool.booked_teu == 100

        # 释放
        assert pool.release_slot(slot) is True
        assert slot.status == SlotStatus.AVAILABLE
        assert pool.booked_teu == 0.0

        # 重新预订
        assert pool.allocate_slot(slot, "B002", "CustomerB") is True
        assert slot.status == SlotStatus.BOOKED
        assert pool.booked_teu == 100

    def test_profit_calculation(self):
        """场景 7: 利润核算 = 总收入 - 总成本"""
        revenue = RevenueBreakdown(
            ocean_freight=150000,
            thc_origin=15000, thc_destination=15000,
            bunker_surcharge=5000,
        )
        cost = CostBreakdown(
            bunker_cost=45000,
            port_charges=20000,
            cargo_handling=15000,
            vessel_operating=50000,
            insurance=10000,
        )

        profit_result = RevenueCalculator.calculate_profit(revenue, cost)
        expected_revenue = revenue.total_revenue
        expected_cost = cost.total_cost
        expected_profit = expected_revenue - expected_cost

        assert profit_result["revenue"] == pytest.approx(expected_revenue, rel=0.01)
        assert profit_result["cost"] == pytest.approx(expected_cost, rel=0.01)
        assert profit_result["profit"] == pytest.approx(expected_profit, rel=0.01)
        # 总收入 170000 > 总成本 140000
        assert profit_result["margin_percent"] > 0
