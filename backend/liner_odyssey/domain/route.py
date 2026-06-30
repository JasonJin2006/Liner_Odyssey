"""航线领域模型"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Optional

logger = logging.getLogger(__name__)


class RouteType(Enum):
    """航线类型"""
    MAINLINE = "干线"             # 洲际干线
    INTRAREGIONAL = "区域内"      # 区域内航线
    FEEDER = "支线"              # 喂给航线
    SHUTTLE = "穿梭"             # 穿梭航线


@dataclass
class Leg:
    """航段 - 两个港口之间的航程"""
    origin_port: str              # 起运港代码
    destination_port: str         # 目的港代码
    distance_nm: float            # 距离 (海里)
    transit_time_hours: float     # 计划航程时间 (小时)

    # 运河通道
    passes_suez: bool = False
    passes_panama: bool = False
    canal_transit_hours: float = 0.0  # 运河通过时间

    @classmethod
    def from_dict(cls, data: dict) -> "Leg":
        return cls(
            origin_port=data["origin_port"],
            destination_port=data["destination_port"],
            distance_nm=data["distance_nm"],
            transit_time_hours=data["transit_time_hours"],
            passes_suez=data.get("passes_suez", False),
            passes_panama=data.get("passes_panama", False),
            canal_transit_hours=data.get("canal_transit_hours", 0.0),
        )

    def actual_transit_time(self, speed_knots: float) -> float:
        """根据实际航速计算航程时间"""
        sea_time = self.distance_nm / speed_knots
        canal_time = self.canal_transit_hours
        return sea_time + canal_time

    def to_dict(self) -> dict:
        return {
            "origin_port": self.origin_port,
            "destination_port": self.destination_port,
            "distance_nm": self.distance_nm,
            "transit_time_hours": self.transit_time_hours,
            "passes_suez": self.passes_suez,
            "passes_panama": self.passes_panama,
            "canal_transit_hours": self.canal_transit_hours,
        }


@dataclass
class Schedule:
    """班期表"""
    route_id: str
    port_code: str                 # 挂靠港口
    arrival_day_of_week: int       # 到港星期几 (0=周一)
    arrival_hour: int              # 到港时间 (小时)
    berth_hours: float             # 在泊时间 (小时)
    departure_day_offset: int      # 离港天数偏移
    departure_hour: int            # 离港时间 (小时)
    is_first_port: bool = False
    is_last_port: bool = False

    @classmethod
    def from_dict(cls, data: dict) -> "Schedule":
        return cls(
            route_id=data["route_id"],
            port_code=data["port_code"],
            arrival_day_of_week=data["arrival_day_of_week"],
            arrival_hour=data["arrival_hour"],
            berth_hours=data["berth_hours"],
            departure_day_offset=data["departure_day_offset"],
            departure_hour=data["departure_hour"],
            is_first_port=data.get("is_first_port", False),
            is_last_port=data.get("is_last_port", False),
        )

    @property
    def arrival_offset_hours(self) -> float:
        """到港时间偏移（相对于航线周起点的小时数）"""
        return self.arrival_day_of_week * 24 + self.arrival_hour

    @property
    def departure_offset_hours(self) -> float:
        """离港时间偏移"""
        return (self.arrival_day_of_week + self.departure_day_offset) * 24 + self.departure_hour

    @property
    def port_stay_hours(self) -> float:
        """在港总停留时间"""
        stay = self.departure_offset_hours - self.arrival_offset_hours
        if stay < 0:
            logger.warning(
                "航线 %s 港口 %s 班期离港时间(%.1f)早于到港时间(%.1f)",
                self.route_id, self.port_code,
                self.departure_offset_hours, self.arrival_offset_hours,
            )
        return stay

    def to_dict(self) -> dict:
        return {
            "route_id": self.route_id,
            "port_code": self.port_code,
            "arrival_day_of_week": self.arrival_day_of_week,
            "arrival_hour": self.arrival_hour,
            "berth_hours": self.berth_hours,
            "departure_day_offset": self.departure_day_offset,
            "departure_hour": self.departure_hour,
            "is_first_port": self.is_first_port,
            "is_last_port": self.is_last_port,
            "port_stay_hours": self.port_stay_hours,
        }


@dataclass
class Route:
    """航线"""
    id: str                        # 航线 ID
    name: str                      # 航线名称
    route_type: RouteType          # 航线类型
    operator: str = ""             # 运营船公司
    rotation: list[str] = field(default_factory=list)  # 挂港顺序 (港口代码列表)
    legs: list[Leg] = field(default_factory=list)      # 航段列表
    schedules: list[Schedule] = field(default_factory=list)  # 班期表
    weekly_frequency: int = 1      # 周班频率 (每周几班)
    round_trip_weeks: int = 8      # 往返周期 (周)
    vessel_requirements: dict = field(default_factory=lambda: {
        "min_teu": 0,
        "max_teu": 24000,
        "min_speed": 12,
        "required_reefer_plugs": 0,
    })

    # 航线绩效
    avg_utilization_rate: float = 0.0     # 平均舱位利用率
    avg_on_time_performance: float = 0.0  # 平均准班率
    total_revenue: float = 0.0
    total_cost: float = 0.0

    @classmethod
    def from_dict(cls, data: dict) -> "Route":
        legs = [Leg.from_dict(l) for l in data.get("legs", [])]
        schedules = [Schedule.from_dict(s) for s in data.get("schedules", [])]
        return cls(
            id=data["id"],
            name=data["name"],
            route_type=RouteType(data["route_type"]),
            operator=data.get("operator", ""),
            rotation=data.get("rotation", []),
            legs=legs,
            schedules=schedules,
            weekly_frequency=data.get("weekly_frequency", 1),
            round_trip_weeks=data.get("round_trip_weeks", 8),
            vessel_requirements=data.get("vessel_requirements", {
                "min_teu": 0, "max_teu": 24000, "min_speed": 12, "required_reefer_plugs": 0,
            }),
            avg_utilization_rate=data.get("avg_utilization", 0.0) / 100 if isinstance(data.get("avg_utilization"), (int, float)) else 0.0,
            avg_on_time_performance=data.get("on_time_performance", 0.0) / 100 if isinstance(data.get("on_time_performance"), (int, float)) else 0.0,
            total_revenue=data.get("total_revenue", 0.0),
            total_cost=data.get("total_cost", 0.0),
        )

    def add_leg(self, origin: str, destination: str, distance_nm: float, speed_knots: float = 18):
        """添加航段"""
        if speed_knots <= 0:
            raise ValueError("航速必须大于 0")
        transit_hours = distance_nm / speed_knots
        leg = Leg(
            origin_port=origin,
            destination_port=destination,
            distance_nm=distance_nm,
            transit_time_hours=transit_hours,
        )
        self.legs.append(leg)

    def total_distance_nm(self) -> float:
        """航线总距离"""
        return sum(leg.distance_nm for leg in self.legs)

    def total_transit_time_hours(self, speed_knots: float = 18) -> float:
        """总航行时间"""
        return sum(leg.actual_transit_time(speed_knots) for leg in self.legs)

    def total_port_time_hours(self) -> float:
        """总在港时间"""
        return sum(max(0, s.port_stay_hours) for s in self.schedules)

    def total_round_trip_hours(self, speed_knots: float = 18) -> float:
        """往返总时间（包含去程和回程）

        海运航线往返 = 去程航行 + 回程航行 + 所有挂靠港在港时间
        回程通常走相同航段但方向相反。
        """
        return 2 * self.total_transit_time_hours(speed_knots) + self.total_port_time_hours()

    def required_vessels(self, speed_knots: float = 18) -> int:
        """
        计算航线所需的船舶数量

        基于往返总时间 / 班期间隔：
          required = round(往返总小时 / (7天 * 24小时 / 每周班次))

        默认 speed_knots=18 为行业经济航速，调用方可根据实际运营航速传入。
        """
        trip_hours = self.total_round_trip_hours(speed_knots)
        weekly_service = 7 * 24 / self.weekly_frequency  # 班次间隔小时
        return max(1, round(trip_hours / weekly_service))

    def profit_margin(self) -> Optional[float]:
        """利润率"""
        if self.total_revenue <= 0:
            return None
        return (self.total_revenue - self.total_cost) / self.total_revenue * 100

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "route_type": self.route_type.value,
            "operator": self.operator,
            "rotation": self.rotation,
            "leg_count": len(self.legs),
            "legs": [leg.to_dict() for leg in self.legs],
            "schedule_count": len(self.schedules),
            "schedules": [s.to_dict() for s in self.schedules],
            "weekly_frequency": self.weekly_frequency,
            "round_trip_weeks": self.round_trip_weeks,
            "vessel_requirements": self.vessel_requirements,
            "total_distance": round(self.total_distance_nm(), 1),
            "total_port_time_hours": round(self.total_port_time_hours(), 1),
            "avg_utilization": round(self.avg_utilization_rate * 100, 1),
            "on_time_performance": round(self.avg_on_time_performance * 100, 1),
            "total_revenue": self.total_revenue,
            "total_cost": self.total_cost,
            "profit_margin": self.profit_margin(),
            "required_vessels": self.required_vessels(),
        }
