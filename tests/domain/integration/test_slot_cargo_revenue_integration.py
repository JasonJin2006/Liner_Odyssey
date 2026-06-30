"""集成校验：Slot + Cargo + Container + Revenue 舱位-货物-收益核算

验证从订舱、配舱、装船到收入计算、利润分析的完整商业链路。
"""

import pytest
from datetime import datetime, timedelta

from backend.liner_odyssey.domain.slot import SlotPool, Slot, SlotCategory, SlotStatus
from backend.liner_odyssey.domain.cargo import Cargo, Booking, BookingStatus, CargoType
from backend.liner_odyssey.domain.revenue import RevenueCalculator, RevenueBreakdown
from backend.liner_odyssey.domain.cost import CostBreakdown


_BASE_TIME = datetime(2026, 7, 1, 8, 0)


def _make_booking(
    booking_id: str,
    teu: float = 1.0,
    rate: float = 1500.0,
    origin: str = "CNSHA",
    destination: str = "SGSIN",
) -> Booking:
    cargo = Cargo(
        id=f"CARGO-{booking_id}",
        cargo_type=CargoType.GENERAL,
        weight_kg=20000.0,
        volume_cbm=30.0,
        teu_required=teu,
        container_type="20'GP",
        freight_rate_per_teu=rate,
    )
    return Booking(
        id=booking_id,
        cargo=cargo,
        shipper="Shipper A",
        consignee="Consignee B",
        origin_port=origin,
        destination_port=destination,
        cut_off_time=_BASE_TIME - timedelta(hours=24),
        earliest_sailing=_BASE_TIME,
        latest_arrival=_BASE_TIME + timedelta(days=30),
    )


class TestSlotCargoAllocation:
    """舱位分配与订舱联动"""

    @staticmethod
    def _make_pool(vessel_imo: str = "IMO001", total_teu: float = 10000.0) -> SlotPool:
        return SlotPool(
            route_id="AEU1", voyage_id="V001E",
            vessel_imo=vessel_imo, total_capacity_teu=total_teu,
        )

    @staticmethod
    def _make_slot(slot_id: str, origin: str = "CNSHA", dest: str = "SGSIN",
                   teu: float = 1.0) -> Slot:
        return Slot(
            id=slot_id, vessel_imo="IMO001", voyage_id="V001E", route_id="AEU1",
            origin_port=origin, destination_port=dest,
            category=SlotCategory.STANDARD, teu_capacity=teu,
            base_price=1000.0, current_price=1000.0,
        )

    def test_book_and_allocate(self):
        """订舱 -> 舱位分配 -> 数量同步"""
        pool = self._make_pool(total_teu=10000.0)
        s = self._make_slot("SLOT-01")
        pool.slots.append(s)

        assert pool.allocate_slot(s, booking_id="BK-001", customer="Shipper A")
        assert s.status == SlotStatus.BOOKED
        assert pool.booked_teu == s.teu_capacity
        assert pool.available_teu == pytest.approx(10000.0 - s.teu_capacity)

    def test_release_frees_capacity(self):
        """取消订舱 -> 释放舱位 -> 容量恢复"""
        pool = self._make_pool(total_teu=10000.0)
        s = self._make_slot("SLOT-02")
        pool.slots.append(s)

        assert pool.allocate_slot(s, booking_id="BK-002", customer="Shipper B")
        assert pool.booked_teu > 0

        assert pool.release_slot(s) is True
        assert s.status == SlotStatus.AVAILABLE
        assert pool.booked_teu == 0.0
        assert pool.available_teu == pytest.approx(10000.0)

    def test_multiple_bookings_reduce_slots(self):
        """多票订舱逐步消耗舱位"""
        pool = self._make_pool(total_teu=500.0)
        slots_data = [
            ("SLOT-M0", 100.0, "CNSHA", "SGSIN"),
            ("SLOT-M1", 200.0, "CNSHA", "SGSIN"),
            ("SLOT-M2", 50.0, "SGSIN", "NLRTM"),
        ]
        for i, (sid, teu, origin, dest) in enumerate(slots_data):
            s = self._make_slot(sid, origin=origin, dest=dest, teu=teu)
            pool.slots.append(s)
            assert pool.allocate_slot(s, booking_id=f"BK-M{i}", customer="Customer")

        expected = 100.0 + 200.0 + 50.0
        assert pool.booked_teu == pytest.approx(expected)
        assert pool.available_teu == pytest.approx(500.0 - expected)
        assert pool.utilization_rate == pytest.approx(expected / 500.0, rel=0.01)


class TestBookingToRevenue:
    """订舱 -> 收入 链路"""

    def test_single_booking_revenue(self):
        """单票订舱收入计算"""
        booking = _make_booking("BK-001", teu=2.0, rate=1500.0)
        revenue = RevenueCalculator.calculate_voyage_revenue(
            [booking], is_peak_season=False,
            current_bunker_price=600.0, base_bunker_price=400.0,
        )
        assert isinstance(revenue, RevenueBreakdown)
        assert revenue.ocean_freight == 3000.0
        assert revenue.thc_origin == 400.0
        assert revenue.thc_destination == 400.0

    def test_multiple_bookings_revenue(self):
        """多票订舱累计收入"""
        bookings = [
            _make_booking("BK-001", teu=1.0, rate=1500.0),
            _make_booking("BK-002", teu=3.0, rate=2000.0),
            _make_booking("BK-003", teu=2.0, rate=1200.0),
        ]
        revenue = RevenueCalculator.calculate_voyage_revenue(bookings)
        expected = 1 * 1500 + 3 * 2000 + 2 * 1200
        assert revenue.ocean_freight == expected

    def test_peak_season_adds_pss(self):
        """旺季附加费生效"""
        booking = _make_booking("BK-PEAK", teu=100.0, rate=1500.0)
        rev_normal = RevenueCalculator.calculate_voyage_revenue(
            [booking], is_peak_season=False
        )
        rev_peak = RevenueCalculator.calculate_voyage_revenue(
            [booking], is_peak_season=True
        )
        assert rev_peak.peak_season_surcharge == 30000.0
        assert rev_normal.peak_season_surcharge == 0.0

    def test_baf_surcharge_increases_with_fuel_price(self):
        """燃油价格上涨 -> BAF 附加费增加"""
        booking = _make_booking("BK-BAF", teu=100.0)
        rev_low = RevenueCalculator.calculate_voyage_revenue(
            [booking], current_bunker_price=400.0, base_bunker_price=400.0,
        )
        rev_high = RevenueCalculator.calculate_voyage_revenue(
            [booking], current_bunker_price=800.0, base_bunker_price=400.0,
        )
        assert rev_high.bunker_surcharge > rev_low.bunker_surcharge


class TestRevenueVsCost:
    """收入 vs 成本 -> 利润分析"""

    def test_profitable_voyage(self):
        """盈利航次计算"""
        bookings = [_make_booking("BK-PROFIT", teu=1000.0, rate=2000.0)]
        revenue = RevenueCalculator.calculate_voyage_revenue(bookings)
        cost = CostBreakdown(
            bunker_cost=300000.0, port_charges=50000.0,
            vessel_operating=150000.0, insurance=30000.0, overhead=15000.0,
        )
        result = RevenueCalculator.calculate_profit(revenue, cost)
        assert result["profit"] > 0
        assert result["margin_percent"] > 0

    def test_loss_voyage(self):
        """亏损航次"""
        bookings = [_make_booking("BK-LOSS", teu=100.0, rate=500.0)]
        revenue = RevenueCalculator.calculate_voyage_revenue(bookings)
        cost = CostBreakdown(
            bunker_cost=200000.0, port_charges=50000.0, vessel_operating=100000.0,
        )
        result = RevenueCalculator.calculate_profit(revenue, cost)
        assert result["profit"] < 0
        assert result["margin_percent"] < 0

    def test_all_freight_components_contribute(self):
        """全部运费组成部分纳入总收入"""
        bookings = [_make_booking("BK-ALL", teu=500.0, rate=1000.0)]
        revenue = RevenueCalculator.calculate_voyage_revenue(
            bookings, is_peak_season=True,
            current_bunker_price=800.0, base_bunker_price=400.0,
        )
        cost = CostBreakdown(bunker_cost=100000.0, port_charges=50000.0)
        result = RevenueCalculator.calculate_profit(revenue, cost)
        assert result["revenue"] > 0
        assert "profit" in result

    def test_revenue_to_dict_contains_all_fields(self):
        """RevenueBreakdown.to_dict 完整"""
        rev = RevenueBreakdown(
            ocean_freight=5000.0, thc_origin=1000.0, thc_destination=1000.0,
            bunker_surcharge=500.0, peak_season_surcharge=1500.0,
        )
        d = rev.to_dict()
        assert d["ocean_freight"] == 5000.0
        assert d["surcharges"]["baf"] == 500.0
        assert d["surcharges"]["pss"] == 1500.0
        assert d["total_freight"] > 0
        assert d["total_revenue"] > 0
