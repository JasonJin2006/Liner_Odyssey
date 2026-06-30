"""Slot 领域模型单元测试"""

import pytest
from datetime import datetime
from liner_odyssey.domain.slot import (
    Slot, SlotPool, SlotStatus, SlotCategory,
)


class TestSlotStatus:
    """SlotStatus 枚举测试"""

    def test_statuses_have_chinese_names(self):
        assert SlotStatus.AVAILABLE.value == "可用"
        assert SlotStatus.BOOKED.value == "已预订"
        assert SlotStatus.ALLOCATED.value == "已配舱"
        assert SlotStatus.LOADED.value == "已装船"
        assert SlotStatus.BLOCKED.value == "已锁定"
        assert SlotStatus.PROTECTED.value == "已保留"

    def test_status_values_are_unique(self):
        values = [s.value for s in SlotStatus]
        assert len(values) == len(set(values))


class TestSlotCategory:
    """SlotCategory 枚举测试"""

    def test_categories_have_values(self):
        assert SlotCategory.PREMIUM.value == "Premium"
        assert SlotCategory.STANDARD.value == "Standard"
        assert SlotCategory.ECONOMY.value == "Economy"
        assert SlotCategory.PROTECTED.value == "Protected"
        assert SlotCategory.REEFER.value == "Reefer"

    def test_category_values_are_unique(self):
        values = [c.value for c in SlotCategory]
        assert len(values) == len(set(values))


class TestSlotConstruction:
    """Slot 构造测试"""

    def test_minimal_construction(self):
        s = Slot(
            id="SLOT001",
            vessel_imo="IMO9876543",
            voyage_id="V001",
            route_id="AE1",
            origin_port="CNSHA",
            destination_port="NLRTM",
        )
        assert s.id == "SLOT001"
        assert s.category == SlotCategory.STANDARD
        assert s.status == SlotStatus.AVAILABLE
        assert s.teu_capacity == 1.0
        assert s.base_price == 0.0
        assert s.current_price == 0.0
        assert s.dynamic_price is False

    def test_full_construction(self):
        s = Slot(
            id="SLOT002",
            vessel_imo="IMO9876543",
            voyage_id="V001",
            route_id="AE1",
            origin_port="CNSHA",
            destination_port="SGSIN",
            category=SlotCategory.PREMIUM,
            teu_capacity=2.0,
            status=SlotStatus.AVAILABLE,
            base_price=2000,
            current_price=2500,
            dynamic_price=True,
        )
        assert s.category == SlotCategory.PREMIUM
        assert s.current_price == 2500

    def test_reefer_slot(self):
        s = Slot(
            id="SLOT003",
            vessel_imo="IMO9876543",
            voyage_id="V001",
            route_id="AE1",
            origin_port="CNSHA",
            destination_port="NLRTM",
            category=SlotCategory.REEFER,
        )
        assert s.category == SlotCategory.REEFER


class TestSlotOperations:
    """Slot 操作测试"""

    def test_is_available_when_available(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        assert s.is_available_for_booking() is True

    def test_is_available_when_protected(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.PROTECTED)
        assert s.is_available_for_booking() is True

    def test_is_not_available_when_booked(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.BOOKED)
        assert s.is_available_for_booking() is False

    def test_is_not_available_when_allocated(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.ALLOCATED)
        assert s.is_available_for_booking() is False

    def test_is_not_available_when_loaded(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.LOADED)
        assert s.is_available_for_booking() is False

    def test_is_not_available_when_blocked(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.BLOCKED)
        assert s.is_available_for_booking() is False

    def test_book_success(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        assert s.book("BK001", "Customer A") is True
        assert s.status == SlotStatus.BOOKED
        assert s.booking_id == "BK001"
        assert s.booked_by == "Customer A"
        assert s.allocated_at is not None

    def test_book_on_booked_fails(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.BOOKED)
        assert s.book("BK002", "Customer B") is False

    def test_book_on_loaded_fails(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.LOADED)
        assert s.book("BK002", "Customer B") is False

    def test_book_on_blocked_fails(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.BLOCKED)
        assert s.book("BK002", "Customer B") is False

    def test_book_protected_slot_success(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.PROTECTED)
        assert s.book("BK003", "VIP Customer") is True

    def test_release_resets_state(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        s.book("BK001", "Customer A")
        s.release()
        assert s.status == SlotStatus.AVAILABLE
        assert s.booking_id is None
        assert s.booked_by is None
        assert s.allocated_at is None

    def test_load_success(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        s.book("BK001", "Customer A")
        assert s.load() is True
        assert s.status == SlotStatus.LOADED

    def test_load_without_booking_fails(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        assert s.load() is False

    def test_load_from_available_fails(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 status=SlotStatus.AVAILABLE)
        assert s.load() is False

    def test_book_and_release_cycle(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        assert s.book("BK001", "Customer A") is True
        s.release()
        assert s.is_available_for_booking() is True
        assert s.book("BK002", "Customer B") is True


class TestSlotToDict:
    """Slot.to_dict 测试"""

    def test_to_dict_basic_fields(self):
        s = Slot(id="SLOT001", vessel_imo="IMO9876543", voyage_id="V001",
                 route_id="AE1", origin_port="CNSHA", destination_port="NLRTM",
                 teu_capacity=1.0, base_price=1500)
        d = s.to_dict()
        assert d["id"] == "SLOT001"
        assert d["vessel_imo"] == "IMO9876543"
        assert d["voyage_id"] == "V001"
        assert d["route_id"] == "AE1"
        assert d["origin_port"] == "CNSHA"
        assert d["destination_port"] == "NLRTM"
        assert d["category"] == "Standard"
        assert d["status"] == "可用"
        assert d["teu_capacity"] == 1.0
        assert d["base_price"] == 1500

    def test_to_dict_current_price_fallback(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B",
                 base_price=1000, current_price=0)
        d = s.to_dict()
        assert d["current_price"] == 0.0

    def test_to_dict_booked_state(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        s.book("BK001", "Customer A")
        d = s.to_dict()
        assert d["status"] == "已预订"
        assert d["booking_id"] == "BK001"
        assert d["booked_by"] == "Customer A"

    def test_to_dict_allocated_at_none(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        d = s.to_dict()
        assert d["allocated_at"] is None

    def test_to_dict_all_keys_present(self):
        s = Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B")
        expected_keys = {
            "id", "vessel_imo", "voyage_id", "route_id",
            "origin_port", "destination_port", "category",
            "teu_capacity", "status", "base_price", "current_price",
            "dynamic_price", "booked_by", "booking_id", "allocated_at",
        }
        assert set(s.to_dict().keys()) == expected_keys


class TestSlotPoolConstruction:
    """SlotPool 构造测试"""

    def test_minimal_construction(self):
        pool = SlotPool(
            route_id="AE1", voyage_id="V001",
            vessel_imo="IMO9876543", total_capacity_teu=5000,
        )
        assert pool.route_id == "AE1"
        assert pool.voyage_id == "V001"
        assert pool.total_capacity_teu == 5000
        assert len(pool.slots) == 0
        assert pool.booked_teu == 0.0

    def test_with_slots(self):
        slots = [
            Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B"),
            Slot(id="S2", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="C"),
        ]
        pool = SlotPool(
            route_id="R1", voyage_id="V1",
            vessel_imo="IMO1", total_capacity_teu=100,
            slots=slots,
        )
        assert len(pool.slots) == 2


class TestSlotPoolOperations:
    """SlotPool 操作测试"""

    @pytest.fixture
    def pool(self):
        slots = [
            Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="CNSHA", destination_port="SGSIN",
                 teu_capacity=2.0),
            Slot(id="S2", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="SGSIN", destination_port="NLRTM",
                 teu_capacity=3.0),
            Slot(id="S3", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="CNSHA", destination_port="NLRTM",
                 teu_capacity=5.0, category=SlotCategory.PREMIUM),
            Slot(id="S4", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="CNSHA", destination_port="NLRTM",
                 teu_capacity=2.0, status=SlotStatus.PROTECTED),
        ]
        return SlotPool(
            route_id="R1", voyage_id="V1",
            vessel_imo="IMO1", total_capacity_teu=100,
            slots=slots,
        )

    def test_available_teu_initially_full(self, pool):
        assert pool.available_teu == 100.0

    def test_available_teu_after_allocation(self, pool):
        slot = pool.find_available_slot("CNSHA", "SGSIN")
        assert slot is not None
        pool.allocate_slot(slot, "BK001", "Customer A")
        assert pool.booked_teu == 2.0
        assert pool.available_teu == 98.0

    def test_utilization_rate(self, pool):
        assert pool.utilization_rate == 0.0
        slot = pool.find_available_slot("SGSIN", "NLRTM")
        pool.allocate_slot(slot, "BK002", "Customer B")
        assert pool.utilization_rate == 3.0 / 100.0

    def test_utilization_rate_zero_capacity(self):
        pool = SlotPool(route_id="R1", voyage_id="V1",
                        vessel_imo="IMO1", total_capacity_teu=0)
        assert pool.utilization_rate == 0.0

    def test_find_available_slot_by_origin_destination(self, pool):
        slot = pool.find_available_slot("CNSHA", "SGSIN")
        assert slot is not None
        assert slot.id == "S1"
        assert slot.origin_port == "CNSHA"
        assert slot.destination_port == "SGSIN"

    def test_find_available_slot_with_category_filter(self, pool):
        slot = pool.find_available_slot("CNSHA", "NLRTM",
                                         category=SlotCategory.PREMIUM)
        assert slot is not None
        assert slot.id == "S3"

    def test_find_available_slot_returns_protected(self, pool):
        """PROTECTED 状态的 slot 也能被找到"""
        # S4 是 PROTECTED, 也应该返回
        slot = pool.find_available_slot("CNSHA", "NLRTM")
        assert slot is not None
        # 由于 S3(AVAILABLE, PREMIUM) 也在前面，返回的是 S3，但关键是 PROTECTED 不阻挡搜索
        assert slot.id in ("S3", "S4")

    def test_find_available_slot_only_protected(self):
        """当只有 PROTECTED slot 时也能找到"""
        protected = Slot(id="S_P", vessel_imo="IMO1", voyage_id="V1",
                         route_id="R1", origin_port="A", destination_port="B",
                         teu_capacity=1.0, status=SlotStatus.PROTECTED)
        pool = SlotPool(
            route_id="R1", voyage_id="V1",
            vessel_imo="IMO1", total_capacity_teu=100,
            slots=[protected],
        )
        s = pool.find_available_slot("A", "B")
        assert s is not None
        assert s.id == "S_P"
        assert s.status == SlotStatus.PROTECTED

    def test_find_available_slot_insufficient_teu(self, pool):
        slot = pool.find_available_slot("CNSHA", "SGSIN", teu=5.0)
        assert slot is None

    def test_find_available_slot_no_match(self, pool):
        slot = pool.find_available_slot("NLRTM", "CNSHA")
        assert slot is None

    def test_allocate_slot_updates_stats(self, pool):
        slot = pool.find_available_slot("CNSHA", "SGSIN")
        assert pool.allocate_slot(slot, "BK001", "Customer A") is True
        assert slot.status == SlotStatus.BOOKED
        assert slot.booking_id == "BK001"

    def test_allocate_slot_fails_when_booked(self, pool):
        slot = pool.find_available_slot("CNSHA", "SGSIN")
        pool.allocate_slot(slot, "BK001", "Customer A")
        assert pool.allocate_slot(slot, "BK002", "Customer C") is False
        # booked_teu 不应该变
        assert pool.booked_teu == 2.0

    def test_check_leg_availability(self, pool):
        assert pool.check_leg_availability("CNSHA", "SGSIN", 10) is True
        assert pool.check_leg_availability("CNSHA", "SGSIN", 200) is False

    def test_check_leg_availability_unknown_leg(self, pool):
        """不存在的航段应可用（默认为0）"""
        assert pool.check_leg_availability("XXX", "YYY", 10) is True


class TestSlotPoolToDict:
    """SlotPool.to_dict 测试"""

    def test_to_dict_basic(self):
        slots = [
            Slot(id="S1", vessel_imo="IMO1", voyage_id="V1",
                 route_id="R1", origin_port="A", destination_port="B"),
        ]
        pool = SlotPool(
            route_id="R1", voyage_id="V1",
            vessel_imo="IMO1", total_capacity_teu=100,
            slots=slots,
        )
        d = pool.to_dict()
        assert d["route_id"] == "R1"
        assert d["voyage_id"] == "V1"
        assert d["total_capacity_teu"] == 100
        assert d["available_teu"] == 100
        assert d["slot_count"] == 1
        assert isinstance(d["slots"], list)
        assert len(d["slots"]) == 1

    def test_to_dict_all_keys_present(self):
        pool = SlotPool(
            route_id="R1", voyage_id="V1",
            vessel_imo="IMO1", total_capacity_teu=100,
        )
        expected_keys = {
            "route_id", "voyage_id", "vessel_imo",
            "total_capacity_teu", "booked_teu", "loaded_teu",
            "rolled_over_teu", "available_teu", "utilization",
            "slot_count", "slots",
        }
        assert set(pool.to_dict().keys()) == expected_keys
