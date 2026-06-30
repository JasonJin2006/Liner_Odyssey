"""共享测试夹具"""

import sys
from pathlib import Path

# 确保 backend 目录在 Python 路径中
_backend_path = Path(__file__).resolve().parent.parent / "backend"
if str(_backend_path) not in sys.path:
    sys.path.insert(0, str(_backend_path))

import pytest
from datetime import datetime

from liner_odyssey.domain.vessel import Vessel, VesselType, VesselStatus
from liner_odyssey.domain.port import Port, Berth, BerthType, PortRegion
from liner_odyssey.domain.route import Route, RouteType, Leg, Schedule
from liner_odyssey.simulation.events import EventBus, EventType, SimulationEvent
from liner_odyssey.simulation.engine import SimulationConfig, SimulationEngine
from liner_odyssey.simulation.metrics import MetricsCollector


@pytest.fixture
def sample_vessels() -> dict[str, Vessel]:
    return {
        "IMO1234567": Vessel(
            imo="IMO1234567",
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
            fuel_consumption_at_berth=15,
            fuel_consumption_at_idle=5,
            status=VesselStatus.IN_PORT,
            current_port_code="CNSHA",
            current_lat=31.23,
            current_lon=121.47,
            total_slots=21000,
        ),
        "IMO7654321": Vessel(
            imo="IMO7654321",
            name="Test Mariner",
            vessel_type=VesselType.PANAMAX,
            capacity_teu=8000,
            capacity_ton=100000,
            length_m=300,
            beam_m=40,
            draft_m=13.5,
            design_speed_knots=20,
            max_speed_knots=23,
            min_speed_knots=10,
            fuel_consumption_at_design=100,
            fuel_consumption_at_berth=10,
            fuel_consumption_at_idle=3,
            status=VesselStatus.IN_PORT,
            current_port_code="CNNGB",
            current_lat=29.87,
            current_lon=121.54,
            total_slots=12000,
        ),
    }


@pytest.fixture
def sample_ports() -> dict[str, Port]:
    shanghai = Port(
        code="CNSHA",
        name="Shanghai",
        latitude=31.23,
        longitude=121.47,
        name_cn="上海",
        region=PortRegion.ASIA_NORTH,
        country="CN",
        berths=[
            Berth(id="SHA-1", name="洋山1", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30),
            Berth(id="SHA-2", name="洋山2", berth_type=BerthType.CONTAINER,
                  length_m=400, depth_m=17, max_vessel_size_teu=24000,
                  crane_count=8, crane_efficiency=30),
        ],
        berth_productivity_moves_per_hour=240,
    )
    ningbo = Port(
        code="CNNGB",
        name="Ningbo",
        latitude=29.87,
        longitude=121.54,
        name_cn="宁波",
        region=PortRegion.ASIA_NORTH,
        country="CN",
        berths=[
            Berth(id="NGB-1", name="穿山1", berth_type=BerthType.CONTAINER,
                  length_m=350, depth_m=16, max_vessel_size_teu=20000,
                  crane_count=6, crane_efficiency=28),
        ],
        berth_productivity_moves_per_hour=180,
    )
    return {"CNSHA": shanghai, "CNNGB": ningbo}


@pytest.fixture
def sample_routes() -> dict[str, Route]:
    route = Route(
        id="TEST-1",
        name="测试航线",
        route_type=RouteType.MAINLINE,
        operator="Test Line",
        rotation=["CNSHA", "CNNGB"],
        legs=[
            Leg(
                origin_port="CNSHA",
                destination_port="CNNGB",
                distance_nm=200,
                transit_time_hours=10,
            ),
        ],
        schedules=[
            Schedule(
                route_id="TEST-1",
                port_code="CNSHA",
                arrival_day_of_week=0,
                arrival_hour=8,
                berth_hours=12,
                departure_day_offset=0,
                departure_hour=20,
                is_first_port=True,
            ),
        ],
    )
    return {"CNSHA": route}


@pytest.fixture
def event_bus() -> EventBus:
    return EventBus(max_size=1000)


@pytest.fixture
def metrics_collector() -> MetricsCollector:
    return MetricsCollector()


@pytest.fixture
def sim_config() -> SimulationConfig:
    config = SimulationConfig(
        duration_days=365,
        initial_speed=1.0,
        event_bus_max_size=5000,
    )
    return config
