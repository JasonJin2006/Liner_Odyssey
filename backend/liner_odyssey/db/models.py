"""SQLAlchemy ORM 模型定义

将领域模型映射到 PostgreSQL 数据库表。
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Column, Integer, Float, String, Boolean, DateTime, Enum,
    ForeignKey, JSON, Text, create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# ============================================================
# 船舶表
# ============================================================
class VesselModel(Base):
    __tablename__ = "vessels"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    imo: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    vessel_type: Mapped[str] = mapped_column(String(20), nullable=False)  # enum value
    capacity_teu: Mapped[float] = mapped_column(Float, nullable=False)
    capacity_ton: Mapped[float] = mapped_column(Float, nullable=False)
    length_m: Mapped[float] = mapped_column(Float)
    beam_m: Mapped[float] = mapped_column(Float)
    draft_m: Mapped[float] = mapped_column(Float)
    design_speed_knots: Mapped[float] = mapped_column(Float)
    max_speed_knots: Mapped[float] = mapped_column(Float)
    min_speed_knots: Mapped[float] = mapped_column(Float, default=12.0)
    fuel_consumption_at_design: Mapped[float] = mapped_column(Float)
    fuel_consumption_at_berth: Mapped[float] = mapped_column(Float, default=0.0)
    fuel_consumption_at_idle: Mapped[float] = mapped_column(Float, default=0.0)
    charter_rate_per_day: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    reefer_plugs: Mapped[int] = mapped_column(Integer, default=0)
    total_slots: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="IN_PORT")
    eedi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cii_rating: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)

    # 运营数据
    current_port_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    current_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current_speed: Mapped[float] = mapped_column(Float, default=0.0)
    total_voyages: Mapped[int] = mapped_column(Integer, default=0)
    total_distance_nm: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ============================================================
# 港口表
# ============================================================
class PortModel(Base):
    __tablename__ = "ports"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    name_cn: Mapped[str] = mapped_column(String(50), default="")
    region: Mapped[str] = mapped_column(String(30), nullable=False)
    country: Mapped[str] = mapped_column(String(50), default="")
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    total_berths: Mapped[int] = mapped_column(Integer, default=0)
    max_draft_m: Mapped[float] = mapped_column(Float, default=15.0)
    yard_capacity_teu: Mapped[int] = mapped_column(Integer, default=0)
    port_charge_per_move: Mapped[float] = mapped_column(Float, default=150.0)
    berth_charge_per_hour: Mapped[float] = mapped_column(Float, default=500.0)
    congestion_factor: Mapped[float] = mapped_column(Float, default=1.0)
    avg_moves_per_hour_per_crane: Mapped[float] = mapped_column(Float, default=25.0)
    rail_connectivity: Mapped[bool] = mapped_column(Boolean, default=False)
    road_connectivity: Mapped[bool] = mapped_column(Boolean, default=False)
    hinterland_population: Mapped[int] = mapped_column(Integer, default=0)
    hinterland_gdp_billion: Mapped[float] = mapped_column(Float, default=0.0)


# ============================================================
# 航线表
# ============================================================
class RouteModel(Base):
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    route_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    route_type: Mapped[str] = mapped_column(String(20), nullable=False)
    operator: Mapped[str] = mapped_column(String(50), default="")
    rotation: Mapped[str] = mapped_column(Text, default="[]")  # JSON 数组
    weekly_frequency: Mapped[int] = mapped_column(Integer, default=1)
    round_trip_weeks: Mapped[int] = mapped_column(Integer, default=8)
    avg_utilization_rate: Mapped[float] = mapped_column(Float, default=0.0)
    avg_on_time_performance: Mapped[float] = mapped_column(Float, default=0.0)


# ============================================================
# 航段表
# ============================================================
class LegModel(Base):
    __tablename__ = "legs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    route_db_id: Mapped[int] = mapped_column(ForeignKey("routes.id"), nullable=False)
    origin_port: Mapped[str] = mapped_column(String(10), nullable=False)
    destination_port: Mapped[str] = mapped_column(String(10), nullable=False)
    distance_nm: Mapped[float] = mapped_column(Float, nullable=False)
    transit_time_hours: Mapped[float] = mapped_column(Float, nullable=False)
    passes_suez: Mapped[bool] = mapped_column(Boolean, default=False)
    passes_panama: Mapped[bool] = mapped_column(Boolean, default=False)
    canal_transit_hours: Mapped[float] = mapped_column(Float, default=0.0)

    route: Mapped[RouteModel] = relationship(backref="legs")


# ============================================================
# 仿真状态表
# ============================================================
class SimulationStateModel(Base):
    __tablename__ = "simulation_states"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sim_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="stopped")  # running/paused/stopped/completed
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sim_time_hours: Mapped[float] = mapped_column(Float, default=0.0)
    speed_factor: Mapped[float] = mapped_column(Float, default=1.0)
    config: Mapped[Optional[str]] = mapped_column(JSON, nullable=True)  # 仿真配置


# ============================================================
# 仿真事件表 (Event Sourcing)
# ============================================================
class SimulationEventModel(Base):
    __tablename__ = "simulation_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sim_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    timestamp: Mapped[float] = mapped_column(Float, nullable=False)  # 仿真时间
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="")
    data: Mapped[Optional[str]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# ============================================================
# 运算器注册表
# ============================================================
class OperatorModel(Base):
    __tablename__ = "operators"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    operator_type: Mapped[str] = mapped_column(String(50), nullable=False)
    version: Mapped[str] = mapped_column(String(20), default="1.0.0")
    endpoint: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), default="inactive")  # active/inactive/error
    description: Mapped[str] = mapped_column(Text, default="")
    last_heartbeat: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
