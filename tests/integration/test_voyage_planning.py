"""
Phase 1 / Iteration 3 — 集成校验测试

跨模块联动验证：Vessel + Voyage + Route + Schedule 的完整航次模拟
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

import pytest
from datetime import datetime, timedelta
from liner_odyssey.domain.vessel import Vessel, VesselType, VesselStatus, VoyageStatus, Voyage
from liner_odyssey.domain.route import Route, RouteType, Leg, Schedule
from liner_odyssey.domain.schedule import VoyageSchedule, ScheduleManager


class TestVesselRouteScheduleIntegration:
    """Vessel + Route + Schedule 集成测试"""

    def test_vessel_on_route_full_voyage(self):
        """场景 1: 创建船舶、航线、制定班期表，生成完整航次"""
        # 1. 创建船舶
        vessel = Vessel(
            imo="IMO9876543",
            name="Test Voyager",
            vessel_type=VesselType.NEW_PANAMAX,
            capacity_teu=14000,
            capacity_ton=160000,
            length_m=366,
            beam_m=48,
            draft_m=15.5,
            design_speed_knots=22,
            max_speed_knots=25,
            min_speed_knots=12,
            fuel_consumption_at_design=150,
            fuel_consumption_at_berth=10,
            fuel_consumption_at_idle=5,
        )
        assert vessel.design_speed_knots == 22
        assert vessel.fuel_consumption_at_speed(22) == pytest.approx(150, rel=0.01)

        # 2. 创建航线
        route = Route(
            id="AE1", name="亚欧干线",
            route_type=RouteType.MAINLINE,
        )
        route.add_leg("SHA", "SIN", 2200, speed_knots=22)
        route.add_leg("SIN", "HAM", 5700, speed_knots=22)

        assert route.total_distance_nm() == pytest.approx(7900, rel=0.01)
        # SHA->SIN: 2200/22 = 100h; SIN->HAM: 5700/22 = 259.09h
        assert route.total_transit_time_hours(22) == pytest.approx(359.09, rel=0.01)

        # 3. 创建班期
        sched = Schedule(
            route_id="AE1", port_code="SHA",
            arrival_day_of_week=0, arrival_hour=8,
            berth_hours=24, departure_day_offset=0, departure_hour=8,
            is_first_port=True,
        )
        route.schedules.append(sched)

        # 4. 创建航次班期表
        planned_dep = datetime(2026, 7, 1, 8, 0)
        planned_arr = planned_dep + timedelta(hours=route.total_transit_time_hours(22))

        voyage_sched = VoyageSchedule(
            voyage_id="AE1-001W",
            route_id="AE1",
            vessel_imo="IMO9876543",
            vessel_name="Test Voyager",
            port_sequence=["SHA", "SIN", "HAM"],
            planned_arrivals={"SHA": planned_dep, "SIN": planned_dep + timedelta(hours=100),
                              "HAM": planned_arr},
            planned_departures={"SHA": planned_dep, "SIN": planned_dep + timedelta(hours=108)},
            total_capacity_teu=14000,
        )

        # 5. 创建航次
        voyage = Voyage(
            vessel_imo="IMO9876543",
            route_id="AE1",
            voyage_number="AE1-001W",
            departure_port="SHA",
            departure_time=planned_dep,
            arrival_port="HAM",
        )
        assert voyage.is_active is False  # 默认 PLANNED
        voyage.status = VoyageStatus.IN_PROGRESS
        assert voyage.is_active is True

        # 6. 验证集成流
        manager = ScheduleManager()
        manager.add_schedule(voyage_sched)
        active = manager.get_active_schedules()
        assert len(active) == 1
        assert active[0].voyage_id == "AE1-001W"

        # 7. 验证运力利用率
        voyage_sched.loaded_teu = 11200  # 80% 利用率
        assert voyage_sched.utilization_rate == pytest.approx(0.8, rel=0.01)

    def test_schedule_deviation_detection(self):
        """场景 2: 模拟班期延误检测"""
        vessel = Vessel(
            imo="IMO1234567", name="Delay Test",
            vessel_type=VesselType.PANAMAX, capacity_teu=8000,
            capacity_ton=100000, length_m=300, beam_m=40, draft_m=13,
            design_speed_knots=20, max_speed_knots=23, min_speed_knots=12,
            fuel_consumption_at_design=100, fuel_consumption_at_berth=8,
            fuel_consumption_at_idle=4,
        )

        planned_dep = datetime(2026, 7, 1, 8, 0)
        voyage_sched = VoyageSchedule(
            voyage_id="TP1-001E",
            route_id="TP1",
            vessel_imo="IMO1234567",
            vessel_name="Delay Test",
            port_sequence=["SHA", "BUS", "LGB"],
            planned_arrivals={"SHA": planned_dep, "BUS": planned_dep + timedelta(hours=120)},
            planned_departures={"SHA": planned_dep, "BUS": planned_dep + timedelta(hours=126)},
        )

        # 模拟到 BUS 延误 6 小时
        voyage_sched.actual_departures["BUS"] = planned_dep + timedelta(hours=132)
        delay = voyage_sched.delay_at_port("BUS")
        assert delay is not None
        assert delay == pytest.approx(6.0, rel=0.1)

        # 检测偏差
        manager = ScheduleManager()
        manager.add_schedule(voyage_sched)
        deviation = manager.detect_schedule_deviation("TP1-001E", threshold_hours=4.0)
        assert deviation is not None
        assert "BUS" in deviation

        # 在阈值内不应检测到偏差
        no_dev = manager.detect_schedule_deviation("TP1-001E", threshold_hours=8.0)
        assert no_dev is None
