"""Cargo 领域模型单元测试"""

import pytest
from datetime import datetime, timedelta
from liner_odyssey.domain.cargo import (
    Cargo, CargoType, Booking, BookingStatus,
)


class TestCargoType:
    """CargoType 枚举测试"""

    def test_types_have_chinese_names(self):
        """所有类型有中文名称"""
        assert CargoType.GENERAL.value == "普货"
        assert CargoType.HIGH_VALUE.value == "高价值"
        assert CargoType.REEFER.value == "冷藏"
        assert CargoType.DANGEROUS.value == "危险品"
        assert CargoType.OVERSIZE.value == "超尺寸"
        assert CargoType.PROJECT.value == "项目货物"
        assert CargoType.BULK.value == "散货"

    def test_reefer_and_refrigerated_same_value(self):
        """REEFER 和 REFRIGERATED 同为 冷藏"""
        assert CargoType.REEFER.value == CargoType.REFRIGERATED.value


class TestBookingStatus:
    """BookingStatus 枚举测试"""

    def test_statuses_have_chinese_names(self):
        """所有状态有中文名称"""
        assert BookingStatus.REQUESTED.value == "已申请"
        assert BookingStatus.CONFIRMED.value == "已确认"
        assert BookingStatus.ALLOCATED.value == "已配舱"
        assert BookingStatus.LOADED.value == "已装船"
        assert BookingStatus.DISCHARGED.value == "已卸船"
        assert BookingStatus.DELIVERED.value == "已交付"
        assert BookingStatus.CANCELLED.value == "已取消"
        assert BookingStatus.ROLLED_OVER.value == "已甩柜"

    def test_status_values_are_unique(self):
        """状态值唯一"""
        values = [s.value for s in BookingStatus]
        assert len(values) == len(set(values))


class TestCargoConstruction:
    """Cargo 构造测试"""

    def test_minimal_construction(self):
        """最小参数构造"""
        c = Cargo(id="CGO001", cargo_type=CargoType.GENERAL)
        assert c.id == "CGO001"
        assert c.description == ""
        assert c.weight_kg == 0.0
        assert c.teu_required == 1.0
        assert c.container_type == "20'GP"

    def test_full_construction(self):
        """全参数构造"""
        c = Cargo(
            id="CGO002", cargo_type=CargoType.DANGEROUS,
            description="锂电池", weight_kg=15000, volume_cbm=30,
            teu_required=1, container_type="20'GP",
            imdg_class="Class 9", un_no="UN3480",
            cargo_value=500000, freight_rate_per_teu=2500,
            is_d2d=True,
        )
        assert c.weight_kg == 15000
        assert c.imdg_class == "Class 9"
        assert c.un_no == "UN3480"

    def test_reefer_cargo(self):
        """冷藏货物"""
        c = Cargo(id="CGO003", cargo_type=CargoType.REEFER,
                  description="冷冻食品", container_type="40'RF")
        assert c.cargo_type == CargoType.REEFER

    def test_oversize_cargo(self):
        """超尺寸货物"""
        c = Cargo(id="CGO004", cargo_type=CargoType.OVERSIZE,
                  description="大型设备", teu_required=2)
        assert c.teu_required == 2.0


class TestCargoFreight:
    """Cargo 运费计算测试"""

    def test_freight_revenue_basic(self):
        """基本运费计算"""
        c = Cargo(id="CGO001", cargo_type=CargoType.GENERAL,
                  teu_required=2, freight_rate_per_teu=1000)
        assert c.freight_revenue() == 2000.0

    def test_freight_revenue_zero_rate(self):
        """零运费率"""
        c = Cargo(id="CGO001", cargo_type=CargoType.GENERAL,
                  teu_required=5, freight_rate_per_teu=0)
        assert c.freight_revenue() == 0.0

    def test_freight_revenue_zero_teu(self):
        """零 TEU"""
        c = Cargo(id="CGO001", cargo_type=CargoType.GENERAL,
                  teu_required=0, freight_rate_per_teu=1000)
        assert c.freight_revenue() == 0.0


class TestCargoToDict:
    """Cargo.to_dict 测试"""

    def test_to_dict_basic_fields(self):
        """to_dict 基本字段"""
        c = Cargo(id="CGO001", cargo_type=CargoType.GENERAL,
                  weight_kg=1000, teu_required=1, freight_rate_per_teu=500)
        d = c.to_dict()
        assert d["id"] == "CGO001"
        assert d["cargo_type"] == "普货"
        assert d["freight_revenue"] == 500.0

    def test_to_dict_dangerous_fields(self):
        """危险品字段完整性"""
        c = Cargo(id="CGO002", cargo_type=CargoType.DANGEROUS,
                  imdg_class="Class 9", un_no="UN3480")
        d = c.to_dict()
        assert d["imdg_class"] == "Class 9"
        assert d["un_no"] == "UN3480"

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        c = Cargo(id="CGO001", cargo_type=CargoType.GENERAL)
        expected_keys = {
            "id", "cargo_type", "description",
            "weight_kg", "volume_cbm", "teu_required", "container_type",
            "imdg_class", "un_no",
            "cargo_value", "freight_rate_per_teu", "is_d2d",
            "freight_revenue",
        }
        assert set(c.to_dict().keys()) == expected_keys


class TestBookingConstruction:
    """Booking 构造测试"""

    @pytest.fixture
    def sample_cargo(self):
        return Cargo(id="CGO001", cargo_type=CargoType.GENERAL,
                     teu_required=2, freight_rate_per_teu=1000)

    def test_minimal_construction(self, sample_cargo):
        """最小参数构造"""
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=sample_cargo,
            shipper="Shipper A", consignee="Consignee B",
            origin_port="CNSHA", destination_port="NLRTM",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now + timedelta(days=30),
        )
        assert b.id == "BK001"
        assert b.status == BookingStatus.REQUESTED
        assert len(b.container_ids) == 0

    def test_full_construction(self, sample_cargo):
        """全参数构造"""
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK002", cargo=sample_cargo,
            shipper="Shipper A", consignee="Consignee B",
            origin_port="CNSHA", destination_port="NLRTM",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now + timedelta(days=30),
            preferred_route_id="AE1", preferred_vessel_imo="IMO1234567",
            status=BookingStatus.CONFIRMED,
            total_freight=5000, surcharges={"BAF": 500, "CAF": 200},
            container_ids=["MSCU1234567"],
        )
        assert b.status == BookingStatus.CONFIRMED
        assert b.total_freight == 5000

    def test_default_status_requested(self, sample_cargo):
        """默认状态为已申请"""
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=sample_cargo,
            shipper="A", consignee="B",
            origin_port="A", destination_port="B",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now,
        )
        assert b.status == BookingStatus.REQUESTED

    def test_created_at_is_set(self, sample_cargo):
        """created_at 自动设置"""
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=sample_cargo,
            shipper="A", consignee="B",
            origin_port="A", destination_port="B",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now,
        )
        assert b.created_at is not None


class TestBookingOperations:
    """Booking 操作测试"""

    @pytest.fixture
    def booking(self):
        cargo = Cargo(id="CGO001", cargo_type=CargoType.GENERAL,
                      teu_required=2, freight_rate_per_teu=1000)
        now = datetime(2026, 6, 26, 12, 0, 0)
        return Booking(
            id="BK001", cargo=cargo,
            shipper="Shipper A", consignee="Consignee B",
            origin_port="CNSHA", destination_port="NLRTM",
            cut_off_time=now, earliest_sailing=now + timedelta(days=3),
            latest_arrival=now + timedelta(days=25),
            total_freight=2000, surcharges={"BAF": 300, "PSS": 150},
        )

    def test_is_on_time_within_window(self, booking):
        """预计到港时间在时间窗内"""
        arrival = booking.earliest_sailing + timedelta(days=1)
        assert booking.is_on_time(arrival) is True

    def test_is_on_time_exact_earliest(self, booking):
        """预计到港恰好在最早可开航时间"""
        assert booking.is_on_time(booking.earliest_sailing) is True

    def test_is_on_time_exact_latest(self, booking):
        """预计到港恰好在最晚需到港时间"""
        assert booking.is_on_time(booking.latest_arrival) is True

    def test_is_on_time_before_window(self, booking):
        """预计到港早于最早可开航"""
        arrival = booking.earliest_sailing - timedelta(days=1)
        assert booking.is_on_time(arrival) is False

    def test_is_on_time_after_window(self, booking):
        """预计到港晚于最晚需到港"""
        arrival = booking.latest_arrival + timedelta(days=1)
        assert booking.is_on_time(arrival) is False

    def test_calculate_total_charge_with_surcharges(self, booking):
        """总费用 = 运费 + 附加费"""
        assert booking.calculate_total_charge() == 2000 + 300 + 150

    def test_calculate_total_charge_no_surcharges(self):
        """无附加费"""
        cargo = Cargo(id="CGO001", cargo_type=CargoType.GENERAL)
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=cargo,
            shipper="A", consignee="B",
            origin_port="A", destination_port="B",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now,
            total_freight=1000,
        )
        assert b.calculate_total_charge() == 1000

    def test_calculate_total_charge_zero(self):
        """零费用"""
        cargo = Cargo(id="CGO001", cargo_type=CargoType.GENERAL)
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=cargo,
            shipper="A", consignee="B",
            origin_port="A", destination_port="B",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now,
        )
        assert b.calculate_total_charge() == 0.0


class TestBookingToDict:
    """Booking.to_dict 测试"""

    def test_to_dict_basic_fields(self):
        """to_dict 基本字段"""
        cargo = Cargo(id="CGO001", cargo_type=CargoType.GENERAL, teu_required=1)
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=cargo,
            shipper="Shipper A", consignee="Consignee B",
            origin_port="CNSHA", destination_port="NLRTM",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now + timedelta(days=30),
            total_freight=2000, surcharges={"BAF": 200},
        )
        d = b.to_dict()
        assert d["id"] == "BK001"
        assert d["status"] == "已申请"
        assert d["total_charge"] == 2200

    def test_to_dict_contains_cargo(self):
        """to_dict 嵌套包含 cargo"""
        cargo = Cargo(id="CGO001", cargo_type=CargoType.GENERAL)
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=cargo,
            shipper="A", consignee="B",
            origin_port="A", destination_port="B",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now,
        )
        d = b.to_dict()
        assert isinstance(d["cargo"], dict)
        assert d["cargo"]["id"] == "CGO001"

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        cargo = Cargo(id="CGO001", cargo_type=CargoType.GENERAL)
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=cargo,
            shipper="A", consignee="B",
            origin_port="A", destination_port="B",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now,
        )
        expected_keys = {
            "id", "cargo", "shipper", "consignee",
            "origin_port", "destination_port",
            "cut_off_time", "earliest_sailing", "latest_arrival",
            "status", "preferred_route_id", "preferred_vessel_imo",
            "allocated_vessel_imo", "allocated_voyage", "allocated_slot_id",
            "total_freight", "surcharges", "total_charge",
            "container_count", "container_ids",
            "created_at", "confirmed_at",
        }
        assert set(b.to_dict().keys()) == expected_keys

    def test_to_dict_confirmed_at_none(self):
        """confirmed_at 为 None 时序列化为 None"""
        cargo = Cargo(id="CGO001", cargo_type=CargoType.GENERAL)
        now = datetime(2026, 6, 26, 12, 0, 0)
        b = Booking(
            id="BK001", cargo=cargo,
            shipper="A", consignee="B",
            origin_port="A", destination_port="B",
            cut_off_time=now, earliest_sailing=now, latest_arrival=now,
        )
        d = b.to_dict()
        assert d["confirmed_at"] is None
