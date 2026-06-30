"""Port 领域模型单元测试"""

import pytest
from liner_odyssey.domain.port import (
    Port, PortRegion, Berth, BerthType,
)


class TestPortRegion:
    """PortRegion 枚举测试"""

    def test_regions_have_chinese_names(self):
        """所有区域都有中文名称"""
        assert PortRegion.ASIA_NORTH.value == "东亚"
        assert PortRegion.EUROPE_NORTH.value == "北欧"
        assert PortRegion.MIDDLE_EAST.value == "中东"

    def test_region_values_are_unique(self):
        """区域值唯一"""
        values = [r.value for r in PortRegion]
        assert len(values) == len(set(values))


class TestBerthType:
    """BerthType 枚举测试"""

    def test_berth_types_have_chinese_names(self):
        """所有泊位类型都有中文名称"""
        assert BerthType.CONTAINER.value == "集装箱"
        assert BerthType.MULTIPURPOSE.value == "多用途"
        assert BerthType.BULK.value == "散货"
        assert BerthType.RORO.value == "滚装"


class TestBerthConstruction:
    """Berth 构造测试"""

    def test_minimal_construction(self):
        """最小参数构造"""
        b = Berth(id="B1", name="Test Berth", berth_type=BerthType.CONTAINER,
                  length_m=300, depth_m=15, max_vessel_size_teu=20000)
        assert b.id == "B1"
        assert b.crane_count == 0
        assert b.crane_efficiency == 25.0
        assert b.is_available is True

    def test_full_construction(self):
        """全参数构造"""
        b = Berth(id="B1", name="Test Berth", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30.0, is_available=True)
        assert b.crane_count == 8

    def test_multipurpose_berth_type(self):
        """多用途泊位"""
        b = Berth(id="B2", name="MP Berth", berth_type=BerthType.MULTIPURPOSE,
                  length_m=200, depth_m=12, max_vessel_size_teu=10000)
        assert b.berth_type == BerthType.MULTIPURPOSE


class TestBerthEfficiency:
    """Berth 效率计算测试"""

    def test_max_throughput_basic(self):
        """基本吞吐量计算"""
        b = Berth(id="B1", name="Test", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30.0)
        assert b.max_throughput_moves_per_hour == 240  # 8 * 30

    def test_max_throughput_zero_cranes(self):
        """无岸桥则吞吐量为零"""
        b = Berth(id="B1", name="Test", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=0)
        assert b.max_throughput_moves_per_hour == 0

    def test_max_throughput_rounding(self):
        """效率浮点数四舍五入"""
        b = Berth(id="B1", name="Test", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=4, crane_efficiency=25.7)
        # round(25.7) = 26, 4 * 26 = 104
        assert b.max_throughput_moves_per_hour == 104

    def test_max_throughput_low_efficiency(self):
        """低效率四舍五入"""
        b = Berth(id="B1", name="Test", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=3, crane_efficiency=20.3)
        # round(20.3) = 20, 3 * 20 = 60
        assert b.max_throughput_moves_per_hour == 60


class TestBerthToDict:
    """Berth.to_dict 测试"""

    def test_to_dict_fields(self):
        """to_dict 字段完整性"""
        b = Berth(id="B1", name="Test Berth", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30.0, is_available=False)
        d = b.to_dict()
        assert d["id"] == "B1"
        assert d["name"] == "Test Berth"
        assert d["berth_type"] == "集装箱"
        assert d["max_throughput_moves_per_hour"] == 240
        assert d["is_available"] is False

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        b = Berth(id="B1", name="Test", berth_type=BerthType.CONTAINER,
                  length_m=300, depth_m=15, max_vessel_size_teu=20000)
        expected_keys = {
            "id", "name", "berth_type", "length_m", "depth_m",
            "max_vessel_size_teu", "crane_count", "crane_efficiency",
            "is_available", "max_throughput_moves_per_hour",
        }
        assert set(b.to_dict().keys()) == expected_keys


class TestPortConstruction:
    """Port 构造测试"""

    def test_minimal_construction(self):
        """最小参数构造"""
        p = Port(code="CNSHA", name="Shanghai",
                 latitude=31.23, longitude=121.47)
        assert p.code == "CNSHA"
        assert p.region == PortRegion.ASIA_NORTH
        assert p.total_berths == 0
        assert p.congestion_factor == 1.0

    def test_full_construction(self):
        """全参数构造"""
        berths = [
            Berth(id="B1", name="Berth1", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30),
        ]
        p = Port(
            code="CNSHA", name="Shanghai", name_cn="上海",
            latitude=31.23, longitude=121.47,
            region=PortRegion.ASIA_NORTH, country="CN",
            berths=berths,
            max_draft_m=16.0, yard_capacity_teu=5_000_000,
            dwell_time_hours=96.0,
            port_charge_per_move=120.0, berth_charge_per_hour=600.0,
            hinterland_population=24_000_000, hinterland_gdp_billion=600.0,
            rail_connectivity=True, road_connectivity=True,
        )
        assert p.total_berths == 1  # auto-derived from len(berths)
        assert p.max_draft_m == 16.0

    def test_post_init_auto_berth_count(self):
        """__post_init__ 自动从 berths 推导泊位数量"""
        berths = [Berth(id=f"B{i}", name=f"B{i}", berth_type=BerthType.CONTAINER,
                        length_m=300, depth_m=15, max_vessel_size_teu=20000)
                  for i in range(5)]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        assert p.total_berths == 5

    def test_post_init_explicit_berth_count_preserved(self):
        """显式指定 total_berths 时不被覆盖"""
        berths = [Berth(id="B1", name="B1", berth_type=BerthType.CONTAINER,
                        length_m=300, depth_m=15, max_vessel_size_teu=20000)]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berths=berths, total_berths=10)
        assert p.total_berths == 10

    def test_post_init_auto_productivity(self):
        """__post_init__ 自动从 berths 计算泊位效率"""
        berths = [
            Berth(id="B1", name="B1", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30),
            Berth(id="B2", name="B2", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=6, crane_efficiency=25),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        # B1: 8*30=240, B2: 6*25=150 => sum=390
        assert p.berth_productivity_moves_per_hour == 390

    def test_post_init_explicit_productivity_preserved(self):
        """显式指定 berth_productivity_moves_per_hour 时不被覆盖"""
        berths = [Berth(id="B1", name="B1", berth_type=BerthType.CONTAINER,
                        length_m=400, depth_m=17, max_vessel_size_teu=24000,
                        crane_count=8, crane_efficiency=30)]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berths=berths, berth_productivity_moves_per_hour=500)
        assert p.berth_productivity_moves_per_hour == 500

    def test_region_enum_default(self):
        """默认区域为 ASIA_NORTH"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0)
        assert p.region == PortRegion.ASIA_NORTH

    def test_country_default_empty(self):
        """默认国家为空字符串"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0)
        assert p.country == ""


class TestPortOperations:
    """Port 运营操作测试"""

    def test_effective_moves_per_hour_normal(self):
        """正常拥堵系数下的有效装卸效率"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berth_productivity_moves_per_hour=200, congestion_factor=1.0)
        assert p.effective_moves_per_hour() == 200.0

    def test_effective_moves_per_hour_congested(self):
        """拥堵状态下效率下降"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berth_productivity_moves_per_hour=200, congestion_factor=1.5)
        assert p.effective_moves_per_hour() == pytest.approx(133.33, rel=1e-2)

    def test_effective_moves_zero_congestion_factor(self):
        """拥堵系数为 0 时默认使用 1.0"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berth_productivity_moves_per_hour=200, congestion_factor=0)
        assert p.effective_moves_per_hour() == 200.0

    def test_effective_moves_negative_congestion_factor(self):
        """拥堵系数为负时默认使用 1.0"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berth_productivity_moves_per_hour=200, congestion_factor=-1.0)
        assert p.effective_moves_per_hour() == 200.0

    def test_get_berth_for_vessel_found(self):
        """找到合适的泊位"""
        berths = [
            Berth(id="B1", name="Small", berth_type=BerthType.CONTAINER,
                  length_m=300, depth_m=14, max_vessel_size_teu=15000,
                  is_available=True),
            Berth(id="B2", name="Large", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  is_available=True),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        result = p.get_berth_for_vessel(vessel_teu=20000, vessel_draft_m=15.0)
        assert result is not None
        assert result.id == "B2"

    def test_get_berth_for_vessel_not_found(self):
        """没有合适的泊位"""
        berths = [
            Berth(id="B1", name="Small", berth_type=BerthType.CONTAINER,
                  length_m=300, depth_m=14, max_vessel_size_teu=15000,
                  is_available=True),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        result = p.get_berth_for_vessel(vessel_teu=20000, vessel_draft_m=13.0)
        assert result is None

    def test_get_berth_for_vessel_unavailable_skipped(self):
        """不可用的泊位被跳过"""
        berths = [
            Berth(id="B1", name="Occupied", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  is_available=False),
            Berth(id="B2", name="Free", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  is_available=True),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        result = p.get_berth_for_vessel(vessel_teu=20000, vessel_draft_m=15.0)
        assert result is not None
        assert result.id == "B2"

    def test_get_berth_for_vessel_draft_too_deep(self):
        """吃水超过泊位水深时排除"""
        berths = [
            Berth(id="B1", name="Shallow", berth_type=BerthType.CONTAINER,
                  length_m=300, depth_m=12, max_vessel_size_teu=20000,
                  is_available=True),
            Berth(id="B2", name="Deep", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=16, max_vessel_size_teu=24000,
                  is_available=True),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        # 吃水 15m 的船不能用 depth_m=12 的泊位
        result = p.get_berth_for_vessel(vessel_teu=18000, vessel_draft_m=15.0)
        assert result is not None
        assert result.id == "B2"

    def test_get_berth_for_vessel_default_draft_zero(self):
        """默认吃水 0 时只检查 TEU"""
        berths = [
            Berth(id="B1", name="Shallow", berth_type=BerthType.CONTAINER,
                  length_m=300, depth_m=12, max_vessel_size_teu=20000,
                  is_available=True),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        # 默认 vessel_draft_m=0.0，不触发吃水过滤
        result = p.get_berth_for_vessel(vessel_teu=18000)
        assert result is not None

    def test_get_berth_skips_bulk_berth_for_container(self):
        """集装箱船不应停靠散货泊位，但可停 MULTIPURPOSE"""
        berths = [
            Berth(id="B1", name="Bulk", berth_type=BerthType.BULK,
                  length_m=300, depth_m=16, max_vessel_size_teu=20000,
                  is_available=True),
            Berth(id="B2", name="Container", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  is_available=True),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        # 默认 not berth_type 时，CONTAINER 船应该优先匹配集装箱/多用途泊位
        result = p.get_berth_for_vessel(vessel_teu=18000, vessel_draft_m=14.0)
        assert result is not None
        assert result.id == "B2"

    def test_get_berth_multipurpose_accepted(self):
        """多用途泊位可接受集装箱船"""
        berths = [
            Berth(id="B1", name="Multi", berth_type=BerthType.MULTIPURPOSE,
                  length_m=300, depth_m=14, max_vessel_size_teu=15000,
                  is_available=True),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        result = p.get_berth_for_vessel(vessel_teu=10000, vessel_draft_m=12.0)
        assert result is not None
        assert result.id == "B1"

    def test_calculate_handling_time_normal(self):
        """正常装卸时间计算"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berth_productivity_moves_per_hour=200)
        time = p.calculate_handling_time(moves=1000)
        assert time == 5.0  # 1000 / 200

    def test_calculate_handling_time_congested(self):
        """拥堵时装卸时间延长"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berth_productivity_moves_per_hour=200, congestion_factor=2.0)
        time = p.calculate_handling_time(moves=1000)
        assert time == 10.0  # 1000 / (200/2)

    def test_calculate_handling_time_zero_moves(self):
        """零装卸量时间为零"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berth_productivity_moves_per_hour=200)
        time = p.calculate_handling_time(moves=0)
        assert time == 0.0

    def test_calculate_handling_time_zero_efficiency(self):
        """零效率返回无穷大"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 berth_productivity_moves_per_hour=0)
        time = p.calculate_handling_time(moves=1000)
        assert time == float("inf")


class TestPortCharges:
    """Port 费用计算测试"""

    def test_calculate_port_charges_basic(self):
        """基本费用计算"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 port_charge_per_move=150.0, berth_charge_per_hour=500.0,
                 pilotage_charge=2000.0, towage_charge=3000.0)
        charges = p.calculate_port_charges(moves=1000, hours_at_berth=12)
        assert charges["stevedore"] == 150_000.0   # 1000 * 150
        assert charges["berth"] == 6_000.0          # 12 * 500
        assert charges["pilotage"] == 2_000.0
        assert charges["towage"] == 3_000.0

    def test_calculate_port_charges_custom_rates(self):
        """自定义费率"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0,
                 port_charge_per_move=200.0, berth_charge_per_hour=800.0,
                 pilotage_charge=5000.0, towage_charge=4000.0)
        charges = p.calculate_port_charges(moves=500, hours_at_berth=24)
        assert charges["stevedore"] == 100_000.0
        assert charges["berth"] == 19_200.0

    def test_calculate_port_charges_zero_moves(self):
        """零装卸量"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0)
        charges = p.calculate_port_charges(moves=0, hours_at_berth=0)
        assert charges["stevedore"] == 0.0
        assert charges["berth"] == 0.0
        assert charges["pilotage"] == 0.0  # 零装卸不应收引航费
        assert charges["towage"] == 0.0    # 零装卸不应收拖轮费

    def test_calculate_port_charges_negative_moves(self):
        """负值 moves 按 0 处理"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0)
        charges = p.calculate_port_charges(moves=-100, hours_at_berth=12)
        assert charges["stevedore"] == 0.0

    def test_calculate_port_charges_all_four_keys(self):
        """返回四个计费项"""
        p = Port(code="TEST", name="Test", latitude=0, longitude=0)
        charges = p.calculate_port_charges(moves=100, hours_at_berth=5)
        assert set(charges.keys()) == {"stevedore", "berth", "pilotage", "towage"}


class TestPortToDict:
    """Port.to_dict 测试"""

    def test_to_dict_fields(self):
        """to_dict 字段完整性"""
        berths = [
            Berth(id="B1", name="Berth1", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30.0),
        ]
        p = Port(
            code="CNSHA", name="Shanghai", name_cn="上海",
            latitude=31.23, longitude=121.47,
            region=PortRegion.ASIA_NORTH, country="CN",
            berths=berths,
            max_draft_m=16.0, yard_capacity_teu=5_000_000,
            dwell_time_hours=96.0, truck_turn_time_min=25.0,
            port_charge_per_move=120.0, berth_charge_per_hour=600.0,
            pilotage_charge=2000.0, towage_charge=3000.0,
            avg_moves_per_hour_per_crane=30.0,
            berth_productivity_moves_per_hour=240,
            congestion_factor=1.2,
            hinterland_population=24_000_000, hinterland_gdp_billion=600.0,
            rail_connectivity=True, road_connectivity=True,
            connected_routes=["AE1", "AE2"],
        )
        d = p.to_dict()
        assert d["code"] == "CNSHA"
        assert d["name"] == "Shanghai"
        assert d["name_cn"] == "上海"
        assert d["region"] == "东亚"
        assert d["country"] == "CN"
        assert d["latitude"] == 31.23
        assert d["longitude"] == 121.47
        assert d["total_berths"] == 1
        assert d["max_draft_m"] == 16.0
        assert d["yard_capacity_teu"] == 5_000_000
        assert d["congestion_factor"] == 1.2
        assert d["rail_connectivity"] is True
        assert d["road_connectivity"] is True
        assert d["connected_routes"] == ["AE1", "AE2"]

    def test_to_dict_berths_serialized(self):
        """to_dict 中的 berths 被正确序列化为 dict 列表"""
        berths = [
            Berth(id="B1", name="Berth1", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30.0),
        ]
        p = Port(code="TEST", name="Test", latitude=0, longitude=0, berths=berths)
        d = p.to_dict()
        assert isinstance(d["berths"], list)
        assert len(d["berths"]) == 1
        assert d["berths"][0]["id"] == "B1"
        assert d["berths"][0]["max_throughput_moves_per_hour"] == 240

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        p = Port(code="CNSHA", name="Shanghai", latitude=31.23, longitude=121.47)
        expected_keys = {
            "code", "name", "name_cn", "region", "country",
            "latitude", "longitude",
            "total_berths", "max_draft_m", "yard_capacity_teu", "berths",
            "dwell_time_hours", "truck_turn_time_min",
            "port_charge_per_move", "berth_charge_per_hour",
            "pilotage_charge", "towage_charge",
            "avg_moves_per_hour_per_crane", "berth_productivity_moves_per_hour",
            "congestion_factor",
            "hinterland_population", "hinterland_gdp_billion",
            "rail_connectivity", "road_connectivity",
            "connected_routes",
        }
        assert set(p.to_dict().keys()) == expected_keys


class TestPortIntegration:
    """Port 集成行为测试"""

    def test_sample_ports_from_conftest(self, sample_ports):
        """复用 conftest 中的夹具验证完整工作流"""
        shanghai = sample_ports["CNSHA"]
        assert shanghai.code == "CNSHA"
        assert shanghai.berth_productivity_moves_per_hour == 240
        assert len(shanghai.berths) == 2

    def test_full_port_workflow(self):
        """完整港口操作工作流"""
        berths = [
            Berth(id="B1", name="Test1", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=16, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30.0),
        ]
        p = Port(code="TEST", name="Test Port", latitude=10, longitude=20,
                 berths=berths, congestion_factor=1.0)

        # 1. 找泊位
        berth = p.get_berth_for_vessel(vessel_teu=18000, vessel_draft_m=14.0)
        assert berth is not None

        # 2. 算装卸时间 (假设 5000 次装卸)
        handling_time = p.calculate_handling_time(moves=5000)
        assert handling_time == pytest.approx(20.83, rel=1e-2)

        # 3. 算港口费用
        charges = p.calculate_port_charges(moves=5000, hours_at_berth=handling_time)
        assert charges["stevedore"] == 750_000.0
        assert charges["berth"] > 0
