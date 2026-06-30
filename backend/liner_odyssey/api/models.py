"""Pydantic API 模型"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class VesselResponse(BaseModel):
    imo: str
    name: str
    vessel_type: str
    capacity_teu: float
    design_speed_knots: float
    status: str
    current_lat: Optional[float] = None
    current_lon: Optional[float] = None
    current_speed: float = 0.0
    current_port_code: Optional[str] = None


class PortResponse(BaseModel):
    code: str
    name: str
    name_cn: str = ""
    region: str
    country: str
    latitude: float
    longitude: float
    congestion_factor: float = 1.0


class RouteResponse(BaseModel):
    id: str
    name: str
    route_type: str
    rotation: list[str]
    total_distance_nm: float
    required_vessels: int


class SimulationStateResponse(BaseModel):
    status: str
    sim_time: dict
    event_count: int = 0


class MetricsResponse(BaseModel):
    total_revenue: float = 0.0
    total_cost: float = 0.0
    total_profit: float = 0.0
    profit_margin: Optional[float] = None
    total_teu_transported: float = 0.0


class OperatorResponse(BaseModel):
    name: str
    version: str
    type: str
    capabilities: list[str] = []
    connected: bool = False
