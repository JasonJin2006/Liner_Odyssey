"""Route 领域模型单元测试"""

import pytest
from liner_odyssey.domain.route import (
    Route, RouteType, Leg, Schedule,
)


class TestRouteType:
    """RouteType 枚举测试"""

    def test_types_have_chinese_names(self):
        """所有类型都有中文名称"""
        assert RouteType.MAINLINE.value == "干线"
        assert RouteType.INTRAREGIONAL.value == "区域内"
        assert RouteType.FEEDER.value == "支线"
        assert RouteType.SHUTTLE.value == "穿梭"

    def test_type_values_are_unique(self):
        """类型值唯一"""
        values = [t.value for t in RouteType]
        assert len(values) == len(set(values))


class TestLegConstruction:
    """Leg 构造测试"""

    def test_minimal_construction(self):
        """最小参数构造"""
        leg = Leg(origin_port="CNSHA", destination_port="CNNGB",
                  distance_nm=100, transit_time_hours=8)
        assert leg.origin_port == "CNSHA"
        assert leg.destination_port == "CNNGB"
        assert leg.passes_suez is False
        assert leg.passes_panama is False
        assert leg.canal_transit_hours == 0.0

    def test_full_construction(self):
        """全参数构造（含运河通道）"""
        leg = Leg(origin_port="CNSHA", destination_port="NLRTM",
                  distance_nm=6600, transit_time_hours=330,
                  passes_suez=True, passes_panama=False, canal_transit_hours=14)
        assert leg.passes_suez is True
        assert leg.canal_transit_hours == 14.0

    def test_actual_transit_time_no_canal(self):
        """无运河时航程时间 = 距离/航速"""
        leg = Leg(origin_port="A", destination_port="B",
                  distance_nm=1000, transit_time_hours=50)
        assert leg.actual_transit_time(speed_knots=20) == 50.0  # 1000/20

    def test_actual_transit_time_with_canal(self):
        """有运河时航程时间 = 海上时间 + 运河通过时间"""
        leg = Leg(origin_port="A", destination_port="B",
                  distance_nm=5200, transit_time_hours=260,
                  passes_suez=True, canal_transit_hours=14)
        expected = 5200 / 20 + 14  # 260 + 14
        assert leg.actual_transit_time(speed_knots=20) == 274.0

    def test_actual_transit_time_zero_distance(self):
        """零距离"""
        leg = Leg(origin_port="A", destination_port="B",
                  distance_nm=0, transit_time_hours=0)
        assert leg.actual_transit_time(speed_knots=20) == 0.0


class TestLegToDict:
    """Leg.to_dict 测试"""

    def test_to_dict_fields(self):
        """to_dict 字段完整性"""
        leg = Leg(origin_port="CNSHA", destination_port="NLRTM",
                  distance_nm=6600, transit_time_hours=330,
                  passes_suez=True, canal_transit_hours=14)
        d = leg.to_dict()
        assert d["origin_port"] == "CNSHA"
        assert d["passes_suez"] is True
        assert d["canal_transit_hours"] == 14.0

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        leg = Leg(origin_port="A", destination_port="B",
                  distance_nm=100, transit_time_hours=5)
        expected_keys = {
            "origin_port", "destination_port", "distance_nm",
            "transit_time_hours", "passes_suez", "passes_panama",
            "canal_transit_hours",
        }
        assert set(leg.to_dict().keys()) == expected_keys


class TestScheduleConstruction:
    """Schedule 构造测试"""

    def test_minimal_construction(self):
        """最小参数构造"""
        s = Schedule(
            route_id="AE1", port_code="CNSHA",
            arrival_day_of_week=0, arrival_hour=8,
            berth_hours=12, departure_day_offset=0, departure_hour=20,
        )
        assert s.route_id == "AE1"
        assert s.is_first_port is False
        assert s.is_last_port is False

    def test_first_last_port(self):
        """首末港标记"""
        s = Schedule(
            route_id="AE1", port_code="CNSHA",
            arrival_day_of_week=0, arrival_hour=8,
            berth_hours=12, departure_day_offset=0, departure_hour=20,
            is_first_port=True, is_last_port=True,
        )
        assert s.is_first_port is True
        assert s.is_last_port is True

    def test_arrival_offset_hours(self):
        """到港时间偏移计算"""
        s = Schedule(
            route_id="AE1", port_code="CNSHA",
            arrival_day_of_week=0, arrival_hour=8,
            berth_hours=12, departure_day_offset=0, departure_hour=20,
        )
        # 周一(0) 8点 = 0*24 + 8 = 8
        assert s.arrival_offset_hours == 8.0

    def test_arrival_offset_midweek(self):
        """周三到港"""
        s = Schedule(
            route_id="AE1", port_code="SGSIN",
            arrival_day_of_week=2, arrival_hour=14,
            berth_hours=12, departure_day_offset=1, departure_hour=8,
        )
        # 周三(2) 14点 = 2*24 + 14 = 62
        assert s.arrival_offset_hours == 62.0

    def test_departure_offset_same_day(self):
        """同天离港"""
        s = Schedule(
            route_id="AE1", port_code="CNSHA",
            arrival_day_of_week=0, arrival_hour=8,
            berth_hours=12, departure_day_offset=0, departure_hour=20,
        )
        # dep = 0*24 + 20 = 20
        assert s.departure_offset_hours == 20.0

    def test_departure_offset_next_day(self):
        """离港跨天"""
        s = Schedule(
            route_id="AE1", port_code="SGSIN",
            arrival_day_of_week=2, arrival_hour=14,
            berth_hours=12, departure_day_offset=1, departure_hour=8,
        )
        # dep = (2+1)*24 + 8 = 80
        assert s.departure_offset_hours == 80.0

    def test_port_stay_hours_same_day(self):
        """同天到离的在港时间"""
        s = Schedule(
            route_id="AE1", port_code="CNSHA",
            arrival_day_of_week=0, arrival_hour=8,
            berth_hours=12, departure_day_offset=0, departure_hour=20,
        )
        # 20 - 8 = 12
        assert s.port_stay_hours == 12.0

    def test_port_stay_hours_overnight(self):
        """跨天在港时间"""
        s = Schedule(
            route_id="AE1", port_code="SGSIN",
            arrival_day_of_week=2, arrival_hour=14,
            berth_hours=12, departure_day_offset=1, departure_hour=8,
        )
        # 80 - 62 = 18
        assert s.port_stay_hours == 18.0

    def test_port_stay_hours_negative_warning(self):
        """离港早于到港时返回负值（同时触发日志警告）"""
        s = Schedule(
            route_id="AE1", port_code="TEST",
            arrival_day_of_week=0, arrival_hour=20,
            berth_hours=12, departure_day_offset=0, departure_hour=8,
        )
        # 8 - 20 = -12
        assert s.port_stay_hours == -12.0


class TestScheduleToDict:
    """Schedule.to_dict 测试"""

    def test_to_dict_fields(self):
        """to_dict 字段完整性"""
        s = Schedule(
            route_id="AE1", port_code="CNSHA",
            arrival_day_of_week=0, arrival_hour=8,
            berth_hours=12, departure_day_offset=0, departure_hour=20,
            is_first_port=True,
        )
        d = s.to_dict()
        assert d["route_id"] == "AE1"
        assert d["port_code"] == "CNSHA"
        assert d["port_stay_hours"] == 12.0

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        s = Schedule(
            route_id="AE1", port_code="CNSHA",
            arrival_day_of_week=0, arrival_hour=8,
            berth_hours=12, departure_day_offset=0, departure_hour=20,
        )
        expected_keys = {
            "route_id", "port_code", "arrival_day_of_week", "arrival_hour",
            "berth_hours", "departure_day_offset", "departure_hour",
            "is_first_port", "is_last_port", "port_stay_hours",
        }
        assert set(s.to_dict().keys()) == expected_keys


class TestRouteConstruction:
    """Route 构造测试"""

    def test_minimal_construction(self):
        """最小参数构造"""
        r = Route(id="AE1", name="Test Route", route_type=RouteType.MAINLINE)
        assert r.id == "AE1"
        assert r.operator == ""
        assert r.weekly_frequency == 1
        assert r.round_trip_weeks == 8

    def test_full_construction(self):
        """全参数构造"""
        legs = [
            Leg("A", "B", 100, 5),
            Leg("B", "C", 200, 10),
        ]
        r = Route(id="AE1", name="Test Route", route_type=RouteType.MAINLINE,
                  operator="Test Line", rotation=["A", "B", "C"],
                  legs=legs, weekly_frequency=2, round_trip_weeks=4)
        assert len(r.legs) == 2
        assert r.weekly_frequency == 2

    def test_feeder_route_type(self):
        """支线航线"""
        r = Route(id="FD1", name="Feeder", route_type=RouteType.FEEDER)
        assert r.route_type == RouteType.FEEDER

    def test_default_vessel_requirements(self):
        """默认船舶要求"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE)
        assert r.vessel_requirements["min_teu"] == 0
        assert r.vessel_requirements["max_teu"] == 24000
        assert r.vessel_requirements["min_speed"] == 12

    def test_default_performance_metrics(self):
        """默认绩效指标为零"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE)
        assert r.avg_utilization_rate == 0.0
        assert r.avg_on_time_performance == 0.0
        assert r.total_revenue == 0.0
        assert r.total_cost == 0.0


class TestRouteOperations:
    """Route 操作计算测试"""

    def test_add_leg(self):
        """添加航段"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE)
        r.add_leg("CNSHA", "CNNGB", 100, 20)
        assert len(r.legs) == 1
        assert r.legs[0].origin_port == "CNSHA"
        assert r.legs[0].transit_time_hours == 5.0  # 100/20

    def test_add_leg_zero_speed_raises_valueerror(self):
        """零航速添加航段抛出 ValueError"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE)
        with pytest.raises(ValueError, match="航速必须大于 0"):
            r.add_leg("CNSHA", "CNNGB", 100, 0)

    def test_add_leg_negative_speed_raises_valueerror(self):
        """负航速添加航段抛出 ValueError"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE)
        with pytest.raises(ValueError, match="航速必须大于 0"):
            r.add_leg("CNSHA", "CNNGB", 100, -5)

    def test_total_distance(self):
        """总距离"""
        legs = [
            Leg("A", "B", 100, 5),
            Leg("B", "C", 200, 10),
            Leg("C", "D", 150, 8),
        ]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE, legs=legs)
        assert r.total_distance_nm() == 450.0

    def test_total_distance_empty_legs(self):
        """无航段时距离为零"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE)
        assert r.total_distance_nm() == 0.0

    def test_total_transit_time(self):
        """总航行时间（含运河）"""
        legs = [
            Leg("A", "B", 5200, 260, passes_suez=True, canal_transit_hours=14),
            Leg("B", "C", 1600, 80),
        ]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE, legs=legs)
        # (5200/20 + 14) + (1600/20) = 274 + 80 = 354
        assert r.total_transit_time_hours(speed_knots=20) == 354.0

    def test_total_port_time(self):
        """总在港时间"""
        schedules = [
            Schedule(route_id="AE1", port_code="A",
                     arrival_day_of_week=0, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20),
            Schedule(route_id="AE1", port_code="B",
                     arrival_day_of_week=2, arrival_hour=14,
                     berth_hours=12, departure_day_offset=1, departure_hour=8),
        ]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE, schedules=schedules)
        # A: 12, B: 18 => 30
        assert r.total_port_time_hours() == 30.0

    def test_total_round_trip_hours(self):
        """往返总时间"""
        legs = [
            Leg("A", "B", 1000, 50),
        ]
        schedules = [
            Schedule(route_id="AE1", port_code="A",
                     arrival_day_of_week=0, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20),
        ]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE,
                  legs=legs, schedules=schedules)
        # 往返 = 2 * (1000/20) + 12 = 100 + 12 = 112
        assert r.total_round_trip_hours(speed_knots=20) == 112.0

    def test_round_trip_no_port_time(self):
        """无在港时间时，往返时间 = 2 * 航行时间"""
        legs = [Leg("A", "B", 500, 25)]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE, legs=legs)
        # 2 * (500/20) + 0 = 50
        assert r.total_round_trip_hours(speed_knots=20) == 50.0

    def test_round_trip_zero_distance(self):
        """零距离航线时往返时间 = 在港时间"""
        legs = [Leg("A", "B", 0, 0)]
        schedules = [
            Schedule(route_id="AE1", port_code="A",
                     arrival_day_of_week=0, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20),
        ]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE,
                  legs=legs, schedules=schedules)
        # 2 * 0 + 12 = 12
        assert r.total_round_trip_hours(speed_knots=20) == 12.0

    def test_round_trip_multi_legs_with_canal(self):
        """多航段含运河时往返时间正确计算"""
        legs_canal = [
            Leg("A", "B", 5200, 260, passes_suez=True, canal_transit_hours=14),
            Leg("B", "A", 5200, 260, passes_suez=True, canal_transit_hours=14),
        ]
        schedules_canal = [
            Schedule(route_id="AE1", port_code="A",
                     arrival_day_of_week=0, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20),
            Schedule(route_id="AE1", port_code="B",
                     arrival_day_of_week=2, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20),
        ]
        r1 = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE,
                   legs=legs_canal, schedules=schedules_canal)
        # transit_time = (5200/20 + 14) + (5200/20 + 14) = 274 + 274 = 548
        # round_trip = 2 * 548 + (12 + 12) = 1096 + 24 = 1120
        assert r1.total_round_trip_hours(speed_knots=20) == 1120.0

    def test_required_vessels_weekly_one(self):
        """周班一条船"""
        legs = [
            Leg("A", "B", 500, 25),
        ]
        schedules = [
            Schedule(route_id="AE1", port_code="A",
                     arrival_day_of_week=0, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20),
            Schedule(route_id="AE1", port_code="B",
                     arrival_day_of_week=1, arrival_hour=6,
                     berth_hours=12, departure_day_offset=0, departure_hour=18),
        ]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE,
                  legs=legs, schedules=schedules)
        # round trip = 2*(500/20) + 12 + 18 = 50 + 12 + 18 = 80h
        # interval = 168h => 80/168 = 0.48 => 1
        assert r.required_vessels(speed_knots=20) == 1

    def test_required_vessels_multi_vessel(self):
        """高频航线需要多船"""
        legs = [
            Leg("A", "B", 3000, 150),
            Leg("B", "A", 3000, 150),
        ]
        r = Route(id="SH1", name="Shuttle", route_type=RouteType.SHUTTLE,
                  legs=legs)
        # round trip = 2 * (3000/20 + 3000/20) = 600h
        # weekly freq=1 => interval=168h => 600/168=3.57 => 4
        assert r.required_vessels(speed_knots=20) == 4

    def test_profit_margin_positive(self):
        """正利润率"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE,
                  total_revenue=1000000, total_cost=800000)
        margin = r.profit_margin()
        assert margin is not None
        assert margin == pytest.approx(20.0, rel=1e-2)

    def test_profit_margin_zero_revenue(self):
        """零营收返回 None"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE,
                  total_revenue=0, total_cost=800000)
        assert r.profit_margin() is None

    def test_profit_margin_negative(self):
        """负利润率"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE,
                  total_revenue=500000, total_cost=1000000)
        margin = r.profit_margin()
        assert margin is not None
        assert margin < 0


class TestRouteToDict:
    """Route.to_dict 测试"""

    def test_to_dict_fields(self):
        """to_dict 字段完整性"""
        legs = [
            Leg("A", "B", 100, 5),
        ]
        schedules = [
            Schedule(route_id="AE1", port_code="A",
                     arrival_day_of_week=0, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20,
                     is_first_port=True),
        ]
        r = Route(id="AE1", name="Test Route", route_type=RouteType.MAINLINE,
                  operator="Test Line", rotation=["A", "B"],
                  legs=legs, schedules=schedules,
                  weekly_frequency=2, round_trip_weeks=4,
                  avg_utilization_rate=0.85, avg_on_time_performance=0.92,
                  total_revenue=1000000, total_cost=800000)
        d = r.to_dict()
        assert d["id"] == "AE1"
        assert d["route_type"] == "干线"
        assert d["leg_count"] == 1
        assert d["weekly_frequency"] == 2
        assert d["round_trip_weeks"] == 4
        assert d["avg_utilization"] == 85.0
        assert d["on_time_performance"] == 92.0
        assert d["total_revenue"] == 1000000
        assert d["total_cost"] == 800000
        assert d["profit_margin"] == 20.0

    def test_to_dict_legs_serialized(self):
        """to_dict 中的 legs 被正确序列化为 dict 列表"""
        legs = [Leg("A", "B", 100, 5)]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE, legs=legs)
        d = r.to_dict()
        assert isinstance(d["legs"], list)
        assert len(d["legs"]) == 1
        assert d["legs"][0]["origin_port"] == "A"

    def test_to_dict_schedules_serialized(self):
        """to_dict 中的 schedules 被正确序列化为 dict 列表"""
        schedules = [
            Schedule(route_id="AE1", port_code="CNSHA",
                     arrival_day_of_week=0, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20),
        ]
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE,
                  schedules=schedules)
        d = r.to_dict()
        assert isinstance(d["schedules"], list)
        assert len(d["schedules"]) == 1
        assert d["schedules"][0]["port_code"] == "CNSHA"

    def test_to_dict_all_keys_present(self):
        """to_dict 包含所有预期键"""
        r = Route(id="AE1", name="Test", route_type=RouteType.MAINLINE)
        expected_keys = {
            "id", "name", "route_type", "operator", "rotation",
            "leg_count", "legs", "schedule_count", "schedules",
            "weekly_frequency", "round_trip_weeks", "vessel_requirements",
            "total_distance", "total_port_time_hours",
            "avg_utilization", "on_time_performance",
            "total_revenue", "total_cost", "profit_margin",
            "required_vessels",
        }
        assert set(r.to_dict().keys()) == expected_keys


class TestRouteIntegration:
    """Route 集成行为测试"""

    def test_sample_routes_from_conftest(self, sample_routes):
        """复用 conftest 中的夹具"""
        route = sample_routes["CNSHA"]
        assert route.id == "TEST-1"
        assert len(route.legs) == 1

    def test_full_route_workflow(self):
        """完整航线工作流"""
        legs = [
            Leg("CNSHA", "SGSIN", 2200, 110),
            Leg("SGSIN", "NLRTM", 5800, 290),
        ]
        schedules = [
            Schedule(route_id="AE1", port_code="CNSHA",
                     arrival_day_of_week=0, arrival_hour=8,
                     berth_hours=12, departure_day_offset=0, departure_hour=20,
                     is_first_port=True),
            Schedule(route_id="AE1", port_code="SGSIN",
                     arrival_day_of_week=5, arrival_hour=6,
                     berth_hours=18, departure_day_offset=0, departure_hour=24),
            Schedule(route_id="AE1", port_code="NLRTM",
                     arrival_day_of_week=12, arrival_hour=8,
                     berth_hours=24, departure_day_offset=1, departure_hour=8,
                     is_last_port=True),
        ]
        r = Route(id="AE1", name="Asia-Europe", route_type=RouteType.MAINLINE,
                  operator="Test", rotation=["CNSHA", "SGSIN", "NLRTM"],
                  legs=legs, schedules=schedules)

        # 总距离
        assert r.total_distance_nm() == 8000.0
        # 总航行时间 @18kn: 2200/18 + 5800/18 = 122.22 + 322.22 = 444.44
        assert r.total_transit_time_hours(speed_knots=18) == pytest.approx(444.44, rel=1e-2)
        # 总在港时间: 12 + 18 + 24 = 54
        assert r.total_port_time_hours() == pytest.approx(54.0)
        # to_dict 完整性
        d = r.to_dict()
        assert d["route_type"] == "干线"
        assert len(d["legs"]) == 2
        assert len(d["schedules"]) == 3
