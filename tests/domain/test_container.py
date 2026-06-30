"""Container 领域模型单元测试"""

import pytest
from datetime import datetime
from liner_odyssey.domain.container import (
    Container, ContainerType, ContainerStatus, ContainerInventory,
)


class TestContainerType:
    """ContainerType 枚举测试"""

    def test_types_have_codes(self):
        """所有箱型有标准代码"""
        assert ContainerType.DRY_20.value == "20'GP"
        assert ContainerType.DRY_40.value == "40'GP"
        assert ContainerType.HIGH_CUBE_40.value == "40'HC"
        assert ContainerType.REEFER_20.value == "20'RF"
        assert ContainerType.REEFER_40.value == "40'RF"
        assert ContainerType.OPEN_TOP_20.value == "20'OT"
        assert ContainerType.FLAT_RACK_20.value == "20'FR"
        assert ContainerType.TANK_20.value == "20'TK"

    def test_type_values_are_unique(self):
        """类型值唯一"""
        values = [t.value for t in ContainerType]
        assert len(values) == len(set(values))


class TestContainerStatus:
    """ContainerStatus 枚举测试"""

    def test_statuses_have_chinese_names(self):
        """所有状态有中文名称"""
        assert ContainerStatus.EMPTY.value == "空箱"
        assert ContainerStatus.LOADED_IMPORT.value == "重箱-进口"
        assert ContainerStatus.LOADED_EXPORT.value == "重箱-出口"
        assert ContainerStatus.ON_VESSEL.value == "在船"
        assert ContainerStatus.IN_REPAIR.value == "维修"
        assert ContainerStatus.DEPOT.value == "堆场存放"

    def test_status_values_are_unique(self):
        """状态值唯一"""
        values = [s.value for s in ContainerStatus]
        assert len(values) == len(set(values))


class TestContainerConstruction:
    """Container 构造测试"""

    def test_minimal_construction(self):
        """最小参数构造"""
        c = Container(id="MSCU1234567", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY)
        assert c.id == "MSCU1234567"
        assert c.owner == ""
        assert c.tare_weight_kg == 0.0
        assert c.payload_kg == 0.0
        assert c.daily_lease_rate == 0.0

    def test_full_construction(self):
        """全参数构造"""
        dt = datetime(2023, 6, 1)
        c = Container(
            id="MSCU1234567", container_type=ContainerType.REEFER_40,
            status=ContainerStatus.LOADED_EXPORT,
            owner="MSC", tare_weight_kg=3800, max_gross_weight_kg=34000,
            payload_kg=28000,
            current_location_type="vessel", current_location_id="IMO1234567",
            last_known_port="CNSHA",
            manufacture_date=dt, daily_lease_rate=2.5,
            size_type_code="45R1", operator_code="MSCU",
        )
        assert c.owner == "MSC"
        assert c.payload_kg == 28000.0
        assert c.manufacture_date == dt

    def test_reefer_container(self):
        """冷藏箱构造"""
        c = Container(id="MAEU9876543", container_type=ContainerType.REEFER_40,
                      status=ContainerStatus.EMPTY)
        assert c.container_type == ContainerType.REEFER_40

    def test_tank_container(self):
        """罐式箱构造"""
        c = Container(id="TGHU5555555", container_type=ContainerType.TANK_20,
                      status=ContainerStatus.EMPTY)
        assert c.container_type == ContainerType.TANK_20


class TestTeuFactor:
    """TEU 折算系数测试"""

    def test_dry_20_is_one(self):
        """20尺普箱 = 1 TEU"""
        c = Container(id="T1", container_type=ContainerType.DRY_20,
                      status=ContainerStatus.EMPTY)
        assert c.teu_factor == 1.0

    def test_reefer_20_is_one(self):
        """20尺冷箱 = 1 TEU"""
        c = Container(id="T2", container_type=ContainerType.REEFER_20,
                      status=ContainerStatus.EMPTY)
        assert c.teu_factor == 1.0

    def test_dry_40_is_two(self):
        """40尺普箱 = 2 TEU"""
        c = Container(id="T3", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY)
        assert c.teu_factor == 2.0

    def test_high_cube_40_is_two(self):
        """40尺高箱 = 2 TEU"""
        c = Container(id="T4", container_type=ContainerType.HIGH_CUBE_40,
                      status=ContainerStatus.EMPTY)
        assert c.teu_factor == 2.0

    def test_reefer_40_is_two(self):
        """40尺冷箱 = 2 TEU"""
        c = Container(id="T5", container_type=ContainerType.REEFER_40,
                      status=ContainerStatus.EMPTY)
        assert c.teu_factor == 2.0

    def test_all_20ft_types_are_one(self):
        """所有 20 尺箱型为 1 TEU"""
        for ct in [ContainerType.DRY_20, ContainerType.REEFER_20,
                    ContainerType.OPEN_TOP_20, ContainerType.FLAT_RACK_20,
                    ContainerType.TANK_20]:
            c = Container(id="T", container_type=ct, status=ContainerStatus.EMPTY)
            assert c.teu_factor == 1.0, f"{ct} should be 1.0 TEU"

    def test_all_40ft_types_are_two(self):
        """所有 40 尺箱型为 2 TEU"""
        for ct in [ContainerType.DRY_40, ContainerType.HIGH_CUBE_40,
                    ContainerType.REEFER_40]:
            c = Container(id="T", container_type=ct, status=ContainerStatus.EMPTY)
            assert c.teu_factor == 2.0, f"{ct} should be 2.0 TEU"


class TestLoadCargo:
    """装货逻辑测试"""

    def test_load_within_limit(self):
        """装载在限重范围内"""
        c = Container(id="T1", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY,
                      tare_weight_kg=3800, max_gross_weight_kg=34000)
        assert c.load_cargo(25000) is True
        assert c.payload_kg == 25000

    def test_load_exceeds_limit(self):
        """超重无法装载"""
        c = Container(id="T1", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY,
                      tare_weight_kg=3800, max_gross_weight_kg=34000)
        assert c.load_cargo(31000) is False  # 3800+31000=34800 > 34000
        assert c.payload_kg == 0.0  # 未成功装载

    def test_load_exact_limit(self):
        """装载到达极限重量"""
        c = Container(id="T1", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY,
                      tare_weight_kg=3800, max_gross_weight_kg=34000)
        max_cargo = 34000 - 3800  # 30200
        assert c.load_cargo(max_cargo) is True
        assert c.payload_kg == max_cargo

    def test_load_zero_cargo(self):
        """零重量装载"""
        c = Container(id="T1", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY,
                      tare_weight_kg=3800, max_gross_weight_kg=34000)
        assert c.load_cargo(0) is True
        assert c.payload_kg == 0.0

    def test_load_updates_payload(self):
        """多次装载累加货重"""
        c = Container(id="T1", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY,
                      tare_weight_kg=3800, max_gross_weight_kg=34000)
        c.load_cargo(10000)
        assert c.payload_kg == 10000
        c.load_cargo(20000)
        # 累加后应为 30000，但不超过 max_gross - tare = 30200
        assert c.payload_kg == 30000

    def test_load_exceeds_capacity_returns_false(self):
        """装载超过最大容量返回 False 且不改变 payload"""
        c = Container(id="T1", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY,
                      tare_weight_kg=3800, max_gross_weight_kg=34000)
        max_cargo = 34000 - 3800  # 30200
        # 先装 20000
        assert c.load_cargo(20000) is True
        assert c.payload_kg == 20000
        # 再装超过余量的值
        assert c.load_cargo(max_cargo - 20000 + 1) is False
        assert c.payload_kg == 20000  # 不应改变


class TestContainerToDict:
    """Container.to_dict 测试"""

    def test_to_dict_basic_fields(self):
        """to_dict 基本字段"""
        c = Container(id="MSCU1234567", container_type=ContainerType.DRY_40,
                      status=ContainerStatus.EMPTY, owner="MSC")
        d = c.to_dict()
        assert d["id"] == "MSCU1234567"
        assert d["container_type"] == "40'GP"
        assert d["status"] == "空箱"
        assert d["teu_factor"] == 2.0

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        c = Container(id="T1", container_type=ContainerType.DRY_20,
                      status=ContainerStatus.EMPTY)
        expected_keys = {
            "id", "container_type", "status", "owner",
            "tare_weight_kg", "max_gross_weight_kg", "payload_kg",
            "teu_factor",
            "current_location_type", "current_location_id",
            "last_known_port",
            "daily_lease_rate", "repair_cost",
            "size_type_code", "operator_code",
        }
        assert set(c.to_dict().keys()) == expected_keys

    def test_to_dict_values_accuracy(self):
        """to_dict 值正确性"""
        c = Container(
            id="MSCU1234567", container_type=ContainerType.REEFER_40,
            status=ContainerStatus.LOADED_EXPORT,
            owner="MSC", tare_weight_kg=3800, max_gross_weight_kg=34000,
            payload_kg=28000,
            current_location_type="vessel", current_location_id="IMO1234567",
            last_known_port="CNSHA",
            daily_lease_rate=2.5, repair_cost=1500.0,
            size_type_code="45R1", operator_code="MSCU",
        )
        d = c.to_dict()
        assert d["tare_weight_kg"] == 3800
        assert d["payload_kg"] == 28000
        assert d["current_location_type"] == "vessel"
        assert d["current_location_id"] == "IMO1234567"
        assert d["daily_lease_rate"] == 2.5
        assert d["repair_cost"] == 1500.0
        assert d["size_type_code"] == "45R1"


class TestContainerInventoryConstruction:
    """ContainerInventory 构造测试"""

    def test_minimal_construction(self):
        """最小参数构造"""
        inv = ContainerInventory(port_code="CNSHA")
        assert inv.port_code == "CNSHA"
        assert inv.empty_count_20 == 0
        assert inv.empty_count_40 == 0
        assert inv.loaded_count_20 == 0
        assert inv.loaded_count_40 == 0

    def test_full_construction(self):
        """全参数构造"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=1000,
                                 empty_count_40=500, loaded_count_20=300,
                                 loaded_count_40=200, repair_count=50)
        assert inv.empty_count_20 == 1000
        assert inv.repair_count == 50

    def test_total_teu_calculation(self):
        """总 TEU 计算"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=100,
                                 empty_count_40=50, loaded_count_20=30,
                                 loaded_count_40=20)
        # 100*1 + 50*2 + 30*1 + 20*2 = 100 + 100 + 30 + 40 = 270
        assert inv.total_teu == 270.0

    def test_total_teu_zero(self):
        """无库存时总 TEU 为零"""
        inv = ContainerInventory(port_code="CNSHA")
        assert inv.total_teu == 0.0

    def test_empty_teu(self):
        """空箱 TEU 计算"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=100,
                                 empty_count_40=50)
        # 100*1 + 50*2 = 200
        assert inv.empty_teu == 200.0


class TestContainerInventoryOperations:
    """ContainerInventory 操作测试"""

    def test_has_empty_20(self):
        """检查 20 尺空箱"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=5,
                                 empty_count_40=3)
        assert inv.has_empty(teu_needed=1, count=3) is True
        assert inv.has_empty(teu_needed=1, count=6) is False

    def test_has_empty_40(self):
        """检查 40 尺空箱"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=5,
                                 empty_count_40=3)
        assert inv.has_empty(teu_needed=2, count=3) is True
        assert inv.has_empty(teu_needed=2, count=5) is False

    def test_take_empty_20_success(self):
        """成功提取 20 尺空箱"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=10,
                                 empty_count_40=5)
        assert inv.take_empty(teu_factor=1, count=3) is True
        assert inv.empty_count_20 == 7

    def test_take_empty_20_insufficient(self):
        """20 尺空箱不足"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=2,
                                 empty_count_40=5)
        assert inv.take_empty(teu_factor=1, count=5) is False
        assert inv.empty_count_20 == 2  # 保持不变

    def test_take_empty_40_success(self):
        """成功提取 40 尺空箱"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=10,
                                 empty_count_40=5)
        assert inv.take_empty(teu_factor=2, count=3) is True
        assert inv.empty_count_40 == 2

    def test_take_empty_40_insufficient(self):
        """40 尺空箱不足"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=10,
                                 empty_count_40=1)
        assert inv.take_empty(teu_factor=2, count=3) is False
        assert inv.empty_count_40 == 1  # 保持不变

    def test_take_empty_boundary_teu_factor_one(self):
        """teu_factor=1.0 时提取 20 尺空箱"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=10,
                                 empty_count_40=5)
        assert inv.take_empty(teu_factor=1.0, count=2) is True
        assert inv.empty_count_20 == 8

    def test_return_empty_20(self):
        """归还 20 尺空箱"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=10)
        inv.return_empty(teu_factor=1, count=5)
        assert inv.empty_count_20 == 15

    def test_return_empty_40(self):
        """归还 40 尺空箱"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_40=10)
        inv.return_empty(teu_factor=2, count=5)
        assert inv.empty_count_40 == 15

    def test_return_empty_boundary(self):
        """teu_factor 边界测试"""
        inv = ContainerInventory(port_code="CNSHA")
        inv.return_empty(teu_factor=1.0, count=1)
        assert inv.empty_count_20 == 1
        inv.return_empty(teu_factor=2.0, count=1)
        assert inv.empty_count_40 == 1


class TestContainerInventoryToDict:
    """ContainerInventory.to_dict 测试"""

    def test_to_dict_fields(self):
        """to_dict 字段完整性"""
        inv = ContainerInventory(port_code="CNSHA", empty_count_20=100,
                                 empty_count_40=50, loaded_count_20=30,
                                 loaded_count_40=20, repair_count=10)
        d = inv.to_dict()
        assert d["port_code"] == "CNSHA"
        assert d["total_teu"] == 270.0
        assert d["empty_teu"] == 200.0
        assert d["repair_count"] == 10

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        inv = ContainerInventory(port_code="CNSHA")
        expected_keys = {
            "port_code", "total_teu", "empty_teu",
            "empty_count_20", "empty_count_40",
            "loaded_count_20", "loaded_count_40",
            "repair_count",
        }
        assert set(inv.to_dict().keys()) == expected_keys
