"""数据完整性测试 - 验证所有加载数据的正确性和合理性

这些测试确保:
1. 港口数据字段完整、数值合理
2. 船舶数据符合真实世界参数范围
3. 航线数据与港口代码一致
4. 贸易数据在合理范围内
"""

from liner_odyssey.data.ports import load_default_ports
from liner_odyssey.data.vessels import load_default_vessels
from liner_odyssey.data.routes import load_default_routes
from liner_odyssey.data.trade_lanes import load_default_trade_lanes, PORT_PAIRINGS


class TestPortDataIntegrity:
    """港口数据完整性"""

    def test_total_port_count(self):
        ports = load_default_ports()
        assert len(ports) >= 20, f"应有至少20个港口, 实际{len(ports)}"

    def test_each_port_has_unique_code(self):
        ports = load_default_ports()
        codes = [p.code for p in ports]
        assert len(codes) == len(set(codes)), "港口代码必须唯一"

    def test_each_port_has_valid_coordinates(self):
        ports = load_default_ports()
        for p in ports:
            assert -90 <= p.latitude <= 90, f"{p.code} 纬度超出范围: {p.latitude}"
            assert -180 <= p.longitude <= 180, f"{p.code} 经度超出范围: {p.longitude}"

    def test_each_port_has_berths(self):
        ports = load_default_ports()
        for p in ports:
            assert len(p.berths) >= 1, f"{p.code} 没有泊位"
            assert p.total_berths >= len(p.berths), f"{p.code} total_berths({p.total_berths}) < 实际泊位数({len(p.berths)})"

    def test_berth_properties_valid(self):
        ports = load_default_ports()
        for p in ports:
            for b in p.berths:
                assert b.length_m >= 100, f"{p.code} {b.id} 泊位长度异常: {b.length_m}m"
                assert b.depth_m >= 8.0, f"{p.code} {b.id} 水深异常: {b.depth_m}m"
                assert b.max_vessel_size_teu >= 5000, f"{p.code} {b.id} 最大船舶太小: {b.max_vessel_size_teu}TEU"
                assert b.crane_count >= 1, f"{p.code} {b.id} 无岸桥"
                assert 15 <= b.crane_efficiency <= 50, f"{p.code} {b.id} 岸桥效率异常: {b.crane_efficiency}"

    def test_port_charges_reasonable(self):
        ports = load_default_ports()
        for p in ports:
            assert p.port_charge_per_move >= 50, f"{p.code} 操作费过低: {p.port_charge_per_move}"
            assert p.port_charge_per_move <= 400, f"{p.code} 操作费过高: {p.port_charge_per_move}"
            assert p.berth_charge_per_hour >= 200, f"{p.code} 泊位费过低: {p.berth_charge_per_hour}"
            assert p.berth_charge_per_hour <= 1500, f"{p.code} 泊位费过高: {p.berth_charge_per_hour}"
            assert p.pilotage_charge >= 1000, f"{p.code} 引航费过低: {p.pilotage_charge}"
            assert p.towage_charge >= 1500, f"{p.code} 拖轮费过低: {p.towage_charge}"

    def test_hinterland_data_reasonable(self):
        ports = load_default_ports()
        for p in ports:
            assert p.hinterland_population >= 200_000, f"{p.code} 腹地人口过小: {p.hinterland_population}"
            assert p.hinterland_gdp_billion >= 2, f"{p.code} 腹地GDP过小: {p.hinterland_gdp_billion}"

    def test_congestion_factor_range(self):
        ports = load_default_ports()
        for p in ports:
            assert 0.8 <= p.congestion_factor <= 2.0, f"{p.code} 拥堵系数异常: {p.congestion_factor}"

    def test_draft_depth_reasonable(self):
        ports = load_default_ports()
        for p in ports:
            assert 8 <= p.max_draft_m <= 25, f"{p.code} 水深异常: {p.max_draft_m}m"

    def test_yard_capacity(self):
        ports = load_default_ports()
        for p in ports:
            assert p.yard_capacity_teu >= 100_000, f"{p.code} 堆场容量过小: {p.yard_capacity_teu}"


class TestVesselDataIntegrity:
    """船舶数据完整性"""

    def test_total_vessel_count(self):
        vessels = load_default_vessels()
        assert len(vessels) >= 8, f"应有至少8艘船, 实际{len(vessels)}"

    def test_each_vessel_has_unique_imo(self):
        vessels = load_default_vessels()
        imos = [v.imo for v in vessels]
        assert len(imos) == len(set(imos)), "IMO号必须唯一"
        for imo in imos:
            assert len(imo) == 7 and imo.isdigit(), f"IMO号格式无效: {imo}"

    def test_vessel_dimensions_reasonable(self):
        vessels = load_default_vessels()
        for v in vessels:
            assert 100 <= v.length_m <= 420, f"{v.name} 船长异常: {v.length_m}m"
            assert 20 <= v.beam_m <= 65, f"{v.name} 船宽异常: {v.beam_m}m"
            assert 5 <= v.draft_m <= 18, f"{v.name} 吃水异常: {v.draft_m}m"
            assert v.length_m / v.beam_m >= 3, f"{v.name} 长宽比异常: {v.length_m}/{v.beam_m}"

    def test_speed_ranges_reasonable(self):
        vessels = load_default_vessels()
        for v in vessels:
            assert 10 <= v.min_speed_knots <= 16, f"{v.name} 最低航速异常: {v.min_speed_knots}"
            assert 14 <= v.max_speed_knots <= 27, f"{v.name} 最大航速异常: {v.max_speed_knots}"
            assert v.min_speed_knots < v.design_speed_knots < v.max_speed_knots, \
                f"{v.name} 航速排序错误: min={v.min_speed_knots} des={v.design_speed_knots} max={v.max_speed_knots}"

    def test_capacity_consistency(self):
        vessels = load_default_vessels()
        for v in vessels:
            assert v.capacity_teu > 0, f"{v.name} TEU容量为0"
            assert v.capacity_ton > 0, f"{v.name} 载重吨为0"
            # 典型: DWT ≈ TEU * 10-14 (不同类型船有差异)
            ratio = v.capacity_ton / v.capacity_teu
            assert 7 <= ratio <= 20, f"{v.name} DWT/TEU 比值异常: {ratio:.1f}"

    def test_fuel_consumption_reasonable(self):
        vessels = load_default_vessels()
        for v in vessels:
            assert v.fuel_consumption_at_design >= 15, f"{v.name} 设计油耗过低: {v.fuel_consumption_at_design}"
            assert v.fuel_consumption_at_design <= 350, f"{v.name} 设计油耗过高: {v.fuel_consumption_at_design}"
            assert v.fuel_consumption_at_berth < v.fuel_consumption_at_design, \
                f"{v.name} 在港油耗不应大于设计油耗"
            assert v.fuel_consumption_at_idle < v.fuel_consumption_at_berth, \
                f"{v.name} 闲置油耗不应大于在港油耗"
            # 闲置油耗约等于总油耗的 2-5%
            idle_ratio = v.fuel_consumption_at_idle / v.fuel_consumption_at_design
            assert 0.01 <= idle_ratio <= 0.10, f"{v.name} 闲置油耗占比异常: {idle_ratio:.2%}"

    def test_reefer_plugs_reasonable(self):
        vessels = load_default_vessels()
        for v in vessels:
            # 冷藏箱插座数通常约为 TEU 容量的 3-8%
            ratio = v.reefer_plugs / v.capacity_teu
            assert 0.01 <= ratio <= 0.15, f"{v.name} 冷藏箱插座占比异常: {ratio:.2%}"

    def test_type_capacity_matches(self):
        vessels = load_default_vessels()
        for v in vessels:
            teu = v.capacity_teu
            vtype = v.vessel_type
            if vtype.name == "ULTRALARGE":
                assert teu >= 15000, f"{v.name} 船型ULCS但TEU={teu}"
            elif vtype.name == "NEW_PANAMAX":
                assert 10000 <= teu < 18000, f"{v.name} 船型NPX但TEU={teu}"
            elif vtype.name == "PANAMAX":
                assert 3000 <= teu < 12000, f"{v.name} 船型PX但TEU={teu}"
            elif vtype.name == "SUB_PANAMAX":
                assert 2000 <= teu < 5000, f"{v.name} 船型SPX但TEU={teu}"
            elif vtype.name == "FEEDER":
                assert 1000 <= teu < 3000, f"{v.name} 船型FEEDER但TEU={teu}"
            elif vtype.name == "SMALL_FEEDER":
                assert teu < 1500, f"{v.name} 船型SFEEDER但TEU={teu}"

    def test_vessel_status_valid(self):
        vessels = load_default_vessels()
        statuses = {v.status.name for v in vessels}
        valid = {"IN_SERVICE", "MAINTENANCE", "LAID_UP", "CHARTERED_IN", "CHARTERED_OUT"}
        assert statuses.issubset(valid), f"存在无效状态: {statuses - valid}"


class TestRouteDataIntegrity:
    """航线数据完整性"""

    def test_total_routes(self):
        routes = load_default_routes()
        assert len(routes) >= 10, f"应有至少10条航线, 实际{len(routes)}"

    def test_route_ports_exist(self):
        routes = load_default_routes()
        ports = {p.code for p in load_default_ports()}
        for r in routes:
            for leg in r.legs:
                assert leg.origin_port in ports, \
                    f"航线{r.id} 起点{leg.origin_port}不在港口数据中"
                assert leg.destination_port in ports, \
                    f"航线{r.id} 终点{leg.destination_port}不在港口数据中"

    def test_route_rotation_consistent(self):
        routes = load_default_routes()
        for r in routes:
            for leg in r.legs:
                _a, _b = leg.origin_port, leg.destination_port
            # 验证 rotation 中的港口顺序与 legs 一致
            if r.legs:
                assert r.rotation[0] == r.legs[0].origin_port, \
                    f"{r.id} rotation首港不匹配"
                assert r.rotation[-1] == r.legs[-1].destination_port, \
                    f"{r.id} rotation末港不匹配"

    def test_distance_reasonable(self):
        routes = load_default_routes()
        for r in routes:
            for leg in r.legs:
                assert leg.distance_nm >= 5, f"{r.id} {leg.origin_port}-{leg.destination_port} 距离过短: {leg.distance_nm}nm"
                assert leg.distance_nm <= 15000, f"{r.id} {leg.origin_port}-{leg.destination_port} 距离过长: {leg.distance_nm}nm"
                assert leg.transit_time_hours >= 1, f"{r.id} 航段时间过短: {leg.transit_time_hours}h"

    def test_weekly_frequency_valid(self):
        routes = load_default_routes()
        for r in routes:
            assert 1 <= r.weekly_frequency <= 7, f"{r.id} 周班频率异常: {r.weekly_frequency}"
            assert r.round_trip_weeks >= 1, f"{r.id} 往返周数异常: {r.round_trip_weeks}"
            # 总航行时间应合理匹配往返周数
            total_transit = sum(l.transit_time_hours for l in r.legs)
            min_hours_for_round_trip = r.round_trip_weeks * 7 * 24 * 0.3
            assert total_transit * 2 >= min_hours_for_round_trip * 0.5, \
                f"{r.id} 航线时间与往返周数不匹配: transit={total_transit}h round_trip={r.round_trip_weeks}w"


class TestTradeLaneIntegrity:
    """贸易航线数据完整性"""

    def test_total_lanes(self):
        lanes = load_default_trade_lanes()
        assert len(lanes) >= 8, f"应有至少8条贸易航线, 实际{len(lanes)}"

    def test_annual_volume_reasonable(self):
        lanes = load_default_trade_lanes()
        for t in lanes:
            assert 500_000 <= t.annual_volume_teu <= 50_000_000, \
                f"{t.id} 年运量异常: {t.annual_volume_teu}"

    def test_freight_rate_reasonable(self):
        lanes = load_default_trade_lanes()
        for t in lanes:
            assert 300 <= t.avg_freight_rate <= 8000, f"{t.id} 运价异常: {t.avg_freight_rate}"

    def test_direction_imbalance_reasonable(self):
        lanes = load_default_trade_lanes()
        for t in lanes:
            assert 0.5 <= t.direction_imbalance <= 2.5, f"{t.id} 方向不平衡异常: {t.direction_imbalance}"

    def test_cargo_mix_sums_to_one(self):
        lanes = load_default_trade_lanes()
        for t in lanes:
            if t.cargo_mix:
                total = sum(t.cargo_mix.values())
                assert abs(total - 1.0) < 0.02, f"{t.id} 货源构成总和={total}, 非1.0"

    def test_port_pairings_collected(self):
        """验证所有贸易航线都有港口配对"""
        lanes = load_default_trade_lanes()
        for t in lanes:
            assert t.id in PORT_PAIRINGS, f"贸易航线{t.id} 缺少港口配对"
