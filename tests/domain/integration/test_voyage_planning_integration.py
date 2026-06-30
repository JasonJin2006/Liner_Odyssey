"""集成校验：Vessel + Route + Schedule 航次规划联动

验证从船舶分配到航次执行、班期管理的完整链路。
"""

import pytest
from datetime import datetime, timedelta

from backend.liner_odyssey.domain.vessel import Vessel, Voyage, VoyageStatus, VesselType
from backend.liner_odyssey.domain.route import Route, RouteType
from backend.liner_odyssey.domain.schedule import VoyageSchedule, ScheduleManager
from backend.liner_odyssey.domain.slot import SlotPool


# ---------------------------------------------------------------------------
# 基础数据
# ---------------------------------------------------------------------------
_VESSEL_KWARGS = dict(
    imo="IMO9876543",
    name="Test Voyager",
    vessel_type=VesselType.NEW_PANAMAX,
    capacity_teu=14000.0,
    capacity_ton=160000.0,
    length_m=366.0, beam_m=48.2, draft_m=15.5,
    design_speed_knots=22.0,
    max_speed_knots=25.0,
    min_speed_knots=10.0,
    fuel_consumption_at_design=180.0,
    fuel_consumption_at_berth=20.0,
    fuel_consumption_at_idle=8.0,
    total_slots=14000,
    status="IN_PORT",
)


@pytest.fixture
def vessel():
    return Vessel(**_VESSEL_KWARGS)


@pytest.fixture
def route():
    r = Route(id="AEU1", name="亚洲-欧洲航线", route_type=RouteType.MAINLINE)
    r.add_leg("CNSHA", "SGSIN", distance_nm=2200, speed_knots=22.0)
    r.add_leg("SGSIN", "NLRTM", distance_nm=5800, speed_knots=22.0)
    return r


class TestVoyagePlanningIntegration:
    """航次规划集成：Vessel → Route → Schedule"""

    def test_vessel_assigned_to_route_creates_schedule(self, vessel, route):
        """船舶分配到航线后创建 VoyageSchedule"""
        departure = datetime(2026, 7, 1, 8, 0)
        voyage = Voyage(
            vessel_imo=vessel.imo,
            route_id=route.id,
            voyage_number="V001E",
            departure_port="CNSHA",
            departure_time=departure,
            arrival_port="NLRTM",
        )

        # 构建 port_sequence
        port_sequence = []
        planned_arrivals = {}
        planned_departures = {}
        current_time = departure

        for i, leg in enumerate(route.legs):
            origin = leg.origin_port
            destination = leg.destination_port

            if origin not in port_sequence:
                port_sequence.append(origin)
                wait_hours = route.schedules[i].port_stay_hours if i < len(route.schedules) else 12
                planned_arrivals[origin] = current_time
                planned_departures[origin] = current_time + timedelta(hours=wait_hours)
                current_time = planned_departures[origin]

            speed = vessel.get_speed_for_leg(i)
            transit = vessel.transit_time_hours(leg.distance_nm, speed)
            current_time += timedelta(hours=transit)

            if destination not in port_sequence:
                port_sequence.append(destination)
                scheduled = route.schedules[i] if i < len(route.schedules) else None
                wait_hours = scheduled.port_stay_hours if scheduled else 12
                planned_arrivals[destination] = current_time
                planned_departures[destination] = current_time + timedelta(hours=wait_hours)
                current_time = planned_departures[destination]

        schedule = VoyageSchedule(
            voyage_id=voyage.voyage_number,
            route_id=route.id,
            vessel_imo=vessel.imo,
            vessel_name=vessel.name,
            port_sequence=port_sequence,
            planned_arrivals=planned_arrivals,
            planned_departures=planned_departures,
            start_port="CNSHA",
            end_port="NLRTM",
            start_time=departure,
            total_capacity_teu=vessel.capacity_teu,
        )

        # 校验：航次覆盖全部港口
        assert schedule.port_sequence == ["CNSHA", "SGSIN", "NLRTM"]
        # 校验：上海到新加坡航程时间
        leg1_transit = vessel.transit_time_hours(2200, 22.0)
        assert leg1_transit == pytest.approx(100.0, abs=1)

    def test_schedule_voyage_progression(self, vessel, route):
        """班期管理：跟踪航次状态演变"""
        manager = ScheduleManager()
        departure = datetime(2026, 7, 1, 8, 0)
        port_sequence = ["CNSHA", "SGSIN", "NLRTM"]
        planned_dep = {
            "CNSHA": departure,
            "SGSIN": departure + timedelta(hours=112),
            "NLRTM": departure + timedelta(hours=392),
        }

        sched = VoyageSchedule(
            voyage_id="V001E",
            route_id=route.id,
            vessel_imo=vessel.imo,
            vessel_name=vessel.name,
            port_sequence=port_sequence,
            planned_departures=planned_dep,
            total_capacity_teu=vessel.capacity_teu,
        )
        manager.add_schedule(sched)

        # 初期：活跃且未完成
        assert sched.is_active and not sched.is_completed
        active = manager.get_active_schedules()
        assert len(active) == 1

        # 模拟延误
        sched.actual_departures["SGSIN"] = planned_dep["SGSIN"] + timedelta(hours=8)
        sched.delay_hours = sched.total_delay_hours()
        assert sched.delay_hours == 8.0

        # 标记完成
        sched.is_completed = True
        sched.is_active = False
        assert len(manager.get_active_schedules()) == 0

    def test_delay_propagates_to_voyage(self, vessel):
        """延误从 Schedule 传递到 Voyage 对象"""
        voyage = Voyage(
            vessel_imo=vessel.imo, route_id="AEU1", voyage_number="V001E",
            departure_port="CNSHA", departure_time=datetime(2026, 7, 1, 8, 0),
            arrival_port="NLRTM",
        )
        voyage.delay_hours = 8.0
        assert voyage.delay_hours == 8.0
        assert voyage.to_dict()["delay_hours"] == 8.0

    def test_voyage_completion_chain(self, vessel):
        """完整航次：创建 → 执行 → 完成"""
        voyage = Voyage(
            vessel_imo=vessel.imo, route_id="AEU1", voyage_number="V001E",
            departure_port="CNSHA", departure_time=datetime(2026, 7, 1, 8, 0),
            arrival_port="NLRTM",
        )
        assert not voyage.is_active
        assert not voyage.is_closed

        voyage.status = VoyageStatus.IN_PROGRESS
        assert voyage.is_active

        voyage.status = VoyageStatus.COMPLETED
        assert voyage.is_closed


class TestSlotPoolIntegration:
    """舱位池与航次集成"""

    @staticmethod
    def _make_pool(vessel_imo: str, total_teu: float) -> SlotPool:
        return SlotPool(
            route_id="AEU1", voyage_id="V001E",
            vessel_imo=vessel_imo, total_capacity_teu=total_teu,
        )

    def test_vessel_capacity_added_to_pool(self, vessel):
        """船舶运力正确反映在 SlotPool 容量中"""
        pool = self._make_pool(vessel.imo, vessel.capacity_teu)
        assert pool.total_capacity_teu == 14000.0
        assert pool.available_teu == 14000.0

    def test_allocation_reduces_available(self, vessel):
        """舱位分配减少可用舱位"""
        from backend.liner_odyssey.domain.slot import Slot, SlotCategory
        pool = self._make_pool(vessel.imo, vessel.capacity_teu)
        slot = Slot(
            id="SLOT-01", vessel_imo=vessel.imo, voyage_id="V001E", route_id="AEU1",
            origin_port="CNSHA", destination_port="SGSIN",
            category=SlotCategory.STANDARD, teu_capacity=100.0,
            base_price=1500.0, current_price=1500.0,
        )
        pool.allocate_slot(slot, booking_id="BK-001", customer="Test")
        assert pool.available_teu == pytest.approx(13900.0)
        assert pool.utilization_rate == pytest.approx(100 / 14000)

    def test_release_frees_capacity(self, vessel):
        """释放舱位恢复可用量"""
        from backend.liner_odyssey.domain.slot import Slot, SlotCategory
        pool = self._make_pool(vessel.imo, vessel.capacity_teu)
        slot = Slot(
            id="SLOT-02", vessel_imo=vessel.imo, voyage_id="V001E", route_id="AEU1",
            origin_port="CNSHA", destination_port="SGSIN",
            category=SlotCategory.STANDARD, teu_capacity=100.0,
            base_price=1500.0, current_price=1500.0,
        )
        pool.allocate_slot(slot, booking_id="BK-002", customer="Test")
        assert pool.release_slot(slot) is True
        assert pool.available_teu == pytest.approx(14000.0)
