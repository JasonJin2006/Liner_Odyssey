"""Schedule 领域模型单元测试"""

import pytest
from datetime import datetime, timedelta
from liner_odyssey.domain.schedule import VoyageSchedule, ScheduleManager


class TestVoyageScheduleConstruction:
    """VoyageSchedule 构造测试"""

    def test_minimal_construction(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO9876543", vessel_name="MSC Test",
        )
        assert vs.voyage_id == "V001"
        assert vs.port_sequence == []
        assert vs.is_active is True
        assert vs.is_completed is False

    def test_full_construction(self):
        now = datetime(2026, 6, 26, 12, 0, 0)
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO9876543", vessel_name="MSC Test",
            port_sequence=["CNSHA", "SGSIN", "NLRTM"],
            total_capacity_teu=5000,
            booked_teu=3500,
            loaded_teu=3200,
            start_port="CNSHA",
            end_port="NLRTM",
            start_time=now,
            end_time=now + timedelta(days=25),
        )
        assert len(vs.port_sequence) == 3
        assert vs.start_port == "CNSHA"
        assert vs.loaded_teu == 3200


class TestVoyageScheduleProperties:
    """VoyageSchedule 属性测试"""

    def test_utilization_rate_normal(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            total_capacity_teu=5000, loaded_teu=4000,
        )
        assert vs.utilization_rate == 0.8

    def test_utilization_rate_zero_capacity(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            total_capacity_teu=0,
        )
        assert vs.utilization_rate == 0.0

    def test_utilization_rate_full(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            total_capacity_teu=5000, loaded_teu=5000,
        )
        assert vs.utilization_rate == 1.0

    def test_utilization_rate_negative_loaded(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            total_capacity_teu=5000, loaded_teu=-100,
        )
        assert vs.utilization_rate == -0.02


class TestVoyageScheduleDelay:
    """VoyageSchedule 延误计算测试"""

    @pytest.fixture
    def schedule(self):
        now = datetime(2026, 6, 26, 12, 0, 0)
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            port_sequence=["CNSHA", "SGSIN", "NLRTM"],
        )
        vs.planned_departures = {
            "CNSHA": now,
            "SGSIN": now + timedelta(hours=48),
            "NLRTM": now + timedelta(hours=120),
        }
        vs.actual_departures = {
            "CNSHA": now + timedelta(hours=2),       # 2h delay
            "SGSIN": now + timedelta(hours=50),       # 2h delay
            "NLRTM": now + timedelta(hours=126),      # 6h delay
        }
        return vs

    def test_delay_at_port_found(self, schedule):
        delay = schedule.delay_at_port("SGSIN")
        assert delay == 2.0

    def test_delay_at_port_no_actual(self, schedule):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            port_sequence=["CNSHA"],
        )
        vs.planned_departures["CNSHA"] = datetime(2026, 6, 26, 12, 0, 0)
        delay = vs.delay_at_port("CNSHA")
        assert delay is None

    def test_delay_at_port_unknown_port(self, schedule):
        delay = schedule.delay_at_port("XXX")
        assert delay is None

    def test_delay_at_port_exact(self):
        now = datetime(2026, 6, 26, 12, 0, 0)
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            port_sequence=["CNSHA"],
        )
        vs.planned_departures["CNSHA"] = now
        vs.actual_departures["CNSHA"] = now
        assert vs.delay_at_port("CNSHA") == 0.0

    def test_total_delay_hours(self, schedule):
        total = schedule.total_delay_hours()
        assert total == 2.0 + 2.0 + 6.0

    def test_total_delay_no_actuals(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            port_sequence=["CNSHA"],
        )
        assert vs.total_delay_hours() == 0.0

    def test_total_delay_partial_actuals(self):
        now = datetime(2026, 6, 26, 12, 0, 0)
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            port_sequence=["CNSHA", "SGSIN"],
        )
        vs.planned_departures["CNSHA"] = now
        vs.planned_departures["SGSIN"] = now + timedelta(hours=24)
        vs.actual_departures["CNSHA"] = now + timedelta(hours=1)
        # SGSIN 没有 actual，不参与计算
        assert vs.total_delay_hours() == 1.0


class TestVoyageScheduleToDict:
    """VoyageSchedule.to_dict 测试"""

    def test_to_dict_basic(self):
        now = datetime(2026, 6, 26, 12, 0, 0)
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO9876543", vessel_name="MSC Test",
            port_sequence=["CNSHA", "SGSIN"],
            total_capacity_teu=5000,
            loaded_teu=4000,
        )
        vs.planned_arrivals["CNSHA"] = now
        vs.planned_departures["CNSHA"] = now
        d = vs.to_dict()
        assert d["voyage_id"] == "V001"
        assert d["vessel_imo"] == "IMO9876543"
        assert d["vessel_name"] == "MSC Test"
        assert d["rotation"] == "CNSHA → SGSIN"
        assert d["utilization"] == 80.0
        assert d["status"] == "active"

    def test_to_dict_empty_port_sequence(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
        )
        d = vs.to_dict()
        assert d["rotation"] == ""

    def test_to_dict_completed_status(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            is_completed=True,
        )
        d = vs.to_dict()
        assert d["status"] == "completed"

    def test_to_dict_all_keys_present(self):
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
        )
        d = vs.to_dict()
        expected_keys = {
            "voyage_id", "route_id", "vessel_imo", "vessel_name",
            "rotation", "port_sequence",
            "planned_arrivals", "planned_departures",
            "actual_arrivals", "actual_departures",
            "is_active", "is_completed", "delay_hours",
            "start_port", "end_port", "start_time", "end_time",
            "total_capacity_teu", "booked_teu", "loaded_teu",
            "utilization", "status",
        }
        assert set(d.keys()) == expected_keys


class TestScheduleManager:
    """ScheduleManager 测试"""

    @pytest.fixture
    def manager(self):
        sm = ScheduleManager()
        sm.add_schedule(VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Alpha",
            is_active=True, is_completed=False,
        ))
        sm.add_schedule(VoyageSchedule(
            voyage_id="V002", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Alpha",
            is_active=False, is_completed=True,
        ))
        sm.add_schedule(VoyageSchedule(
            voyage_id="V003", route_id="TP1",
            vessel_imo="IMO2", vessel_name="Beta",
            is_active=True, is_completed=False,
        ))
        return sm

    def test_add_schedule(self, manager):
        assert len(manager.schedules) == 3

    def test_get_vessel_schedule(self, manager):
        schedules = manager.get_vessel_schedule("IMO1")
        assert len(schedules) == 2

    def test_get_vessel_schedule_no_match(self, manager):
        schedules = manager.get_vessel_schedule("IMO999")
        assert len(schedules) == 0

    def test_get_active_schedules(self, manager):
        active = manager.get_active_schedules()
        assert len(active) == 2  # V001 and V003

    def test_to_dict(self, manager):
        d = manager.to_dict()
        assert d["schedule_count"] == 3
        assert "V001" in d["schedules"]
        assert "V002" in d["schedules"]


class TestScheduleManagerDeviation:
    """ScheduleManager.detect_schedule_deviation 测试"""

    @pytest.fixture
    def manager(self):
        sm = ScheduleManager()
        now = datetime(2026, 6, 26, 12, 0, 0)
        vs = VoyageSchedule(
            voyage_id="V001", route_id="AE1",
            vessel_imo="IMO1", vessel_name="Test",
            port_sequence=["CNSHA", "SGSIN"],
        )
        vs.planned_departures["CNSHA"] = now
        vs.planned_departures["SGSIN"] = now + timedelta(hours=48)
        vs.actual_departures["CNSHA"] = now + timedelta(hours=1)  # 1h delay
        vs.actual_departures["SGSIN"] = now + timedelta(hours=52)  # 4h delay
        sm.add_schedule(vs)
        return sm

    def test_deviation_detected(self, manager):
        result = manager.detect_schedule_deviation("V001", threshold_hours=2.0)
        assert result is not None
        assert "SGSIN" in result

    def test_no_deviation_under_threshold(self, manager):
        result = manager.detect_schedule_deviation("V001", threshold_hours=5.0)
        assert result is None

    def test_unknown_voyage(self, manager):
        result = manager.detect_schedule_deviation("V999")
        assert result is None
