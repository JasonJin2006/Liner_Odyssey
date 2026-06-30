"""船舶领域模型"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class VesselType(Enum):
    ULTRALARGE = "ULCS"        # 超大型集装箱船 18000+ TEU
    NEW_PANAMAX = "NPX"        # 新巴拿马型 12000-17999 TEU
    PANAMAX = "PX"             # 巴拿马型 3000-11999 TEU
    SUB_PANAMAX = "SPX"        # 亚巴拿马型 2000-2999 TEU
    FEEDER = "FEEDER"          # 支线型 1000-1999 TEU
    SMALL_FEEDER = "SFEEDER"   # 小型支线 < 1000 TEU


class VesselStatus(Enum):
    IN_PORT = auto()          # 在港
    AT_SEA = auto()           # 在航
    IN_SERVICE = auto()       # 运营中（兼容旧名，等价于在港或在航）
    MAINTENANCE = auto()      # 维修
    LAID_UP = auto()          # 闲置
    CHARTERED_IN = auto()     # 租入
    CHARTERED_OUT = auto()    # 租出


class VoyageStatus(Enum):
    """航次状态"""
    PLANNED = auto()          # 已计划
    IN_PROGRESS = auto()      # 进行中
    COMPLETED = auto()        # 已完成
    CANCELLED = auto()        # 已取消


@dataclass
class Vessel:
    """船舶"""
    imo: str                     # IMO 编号
    name: str                    # 船名
    vessel_type: VesselType      # 船舶类型
    capacity_teu: float          # 标箱容量 (TEU)
    capacity_ton: float          # 载重吨 (DWT)
    length_m: float              # 船长 (m)
    beam_m: float                # 船宽 (m)
    draft_m: float               # 吃水 (m)
    design_speed_knots: float    # 设计航速 (节)
    max_speed_knots: float       # 最大航速
    min_speed_knots: float       # 最低航速（经济航速）

    # 油耗参数 (吨/天)
    fuel_consumption_at_design: float  # 设计航速油耗
    fuel_consumption_at_berth: float   # 在港油耗
    fuel_consumption_at_idle: float    # 闲置油耗

    # 租约信息
    charter_rate_per_day: Optional[float] = None  # 日租金
    charter_start: Optional[datetime] = None
    charter_end: Optional[datetime] = None

    # 运营状态
    status: VesselStatus = VesselStatus.IN_PORT
    current_port_code: Optional[str] = None    # 当前所在港口
    current_lat: Optional[float] = None        # 当前纬度
    current_lon: Optional[float] = None        # 当前经度
    current_speed: float = 0.0                 # 当前航速 (节)

    # 舱位结构
    total_slots: int = 0          # 总舱位数
    reefer_plugs: int = 0         # 冷藏箱插座数

    # 运营历史
    total_voyages: int = 0
    total_distance_nm: float = 0.0

    # 航速策略（覆盖默认航速，按航段索引映射）
    speed_strategy: dict[int, float] = field(default_factory=dict)

    # 碳排放
    eedi: Optional[float] = None  # EEDI 设计能效指数
    cii_rating: Optional[str] = None  # CII 评级 (A-E)

    def __post_init__(self):
        if self.total_slots == 0:
            # 舱位数默认等于 TEU 容量；如有业务需要可显式设置更多
            self.total_slots = int(self.capacity_teu)

    def fuel_consumption_at_speed(self, speed_knots: float, warn_on_excess: bool = True) -> float:
        """
        计算指定航速下的日油耗（吨/天）

        使用立方定律近似：consumption ∝ speed³

        参数:
            speed_knots: 当前航速（节）
            warn_on_excess: 航速超过设计航速时是否发出警告
        """
        if speed_knots <= 0:
            return self.fuel_consumption_at_idle

        if warn_on_excess and speed_knots > self.max_speed_knots:
            logger.warning(
                "航速 %.1f 节超过 %s 最大航速 %.1f 节",
                speed_knots, self.name, self.max_speed_knots,
            )

        consumption = self.fuel_consumption_at_design * (speed_knots / self.design_speed_knots) ** 3
        # 低速时立方定律低估油耗，不应低于 idle 油耗
        return max(consumption, self.fuel_consumption_at_idle)

    def transit_time_hours(self, distance_nm: float, speed_knots: float) -> float:
        """计算航程时间（小时）"""
        if speed_knots <= 0:
            raise ValueError("航速必须大于 0")
        return distance_nm / speed_knots

    def get_effective_capacity(self, season_factor: float = 1.0) -> float:
        """
        获取有效运力

        考虑：
        - 季节性因素
        - 运营状态（维修/闲置影响）
        - 租约状态（租出船不贡献运力）
        """
        if self.status == VesselStatus.LAID_UP:
            return 0.0
        if self.status == VesselStatus.CHARTERED_OUT:
            return 0.0
        if self.status == VesselStatus.MAINTENANCE:
            # 维修期不受季节波动影响，仅减少 5% 运力
            return self.capacity_teu * 0.95
        return self.capacity_teu * season_factor

    def set_speed_for_leg(self, leg_index: int, speed_knots: float):
        """设置某航段的计划航速"""
        speed = max(self.min_speed_knots, min(speed_knots, self.max_speed_knots))
        if speed != speed_knots:
            logger.warning(
                "航速 %.1f 节超限，已钳位至 [%.1f, %.1f]",
                speed_knots, self.min_speed_knots, self.max_speed_knots,
            )
        self.speed_strategy[leg_index] = speed

    def get_speed_for_leg(self, leg_index: int, default_speed: float = 18.0) -> float:
        """获取某航段的计划航速"""
        return self.speed_strategy.get(leg_index, default_speed)

    def clear_speed_strategy(self):
        """清除所有航段的航速策略"""
        self.speed_strategy.clear()

    @classmethod
    def from_dict(cls, data: dict) -> "Vessel":
        return cls(
            imo=data["imo"],
            name=data["name"],
            vessel_type=VesselType(data["vessel_type"]),
            capacity_teu=data["capacity_teu"],
            capacity_ton=data["capacity_ton"],
            length_m=data["length_m"],
            beam_m=data["beam_m"],
            draft_m=data["draft_m"],
            design_speed_knots=data["design_speed_knots"],
            max_speed_knots=data["max_speed_knots"],
            min_speed_knots=data["min_speed_knots"],
            fuel_consumption_at_design=data["fuel_consumption_at_design"],
            fuel_consumption_at_berth=data["fuel_consumption_at_berth"],
            fuel_consumption_at_idle=data["fuel_consumption_at_idle"],
            status=VesselStatus[data.get("status", "IN_PORT")],
            current_port_code=data.get("current_port_code"),
            current_lat=data.get("current_lat"),
            current_lon=data.get("current_lon"),
            current_speed=data.get("current_speed", 0.0),
            total_slots=data.get("total_slots", 0),
            reefer_plugs=data.get("reefer_plugs", 0),
            total_voyages=data.get("total_voyages", 0),
            total_distance_nm=data.get("total_distance_nm", 0.0),
            charter_rate_per_day=data.get("charter_rate_per_day"),
        )

    def to_dict(self) -> dict:
        return {
            "imo": self.imo,
            "name": self.name,
            "vessel_type": self.vessel_type.value,
            "capacity_teu": self.capacity_teu,
            "capacity_ton": self.capacity_ton,
            "length_m": self.length_m,
            "beam_m": self.beam_m,
            "draft_m": self.draft_m,
            "design_speed_knots": self.design_speed_knots,
            "max_speed_knots": self.max_speed_knots,
            "min_speed_knots": self.min_speed_knots,
            "fuel_consumption_at_design": self.fuel_consumption_at_design,
            "fuel_consumption_at_berth": self.fuel_consumption_at_berth,
            "fuel_consumption_at_idle": self.fuel_consumption_at_idle,
            "status": self.status.name,
            "current_port_code": self.current_port_code,
            "current_lat": self.current_lat,
            "current_lon": self.current_lon,
            "current_speed": self.current_speed,
            "total_slots": self.total_slots,
            "reefer_plugs": self.reefer_plugs,
            "total_voyages": self.total_voyages,
            "total_distance_nm": round(self.total_distance_nm, 1),
            "charter_rate_per_day": self.charter_rate_per_day,
        }


@dataclass
class Voyage:
    """航次 - 船舶在一条航线上的一次完整往返"""
    vessel_imo: str
    route_id: str
    voyage_number: str
    departure_port: str
    departure_time: datetime
    arrival_port: str
    arrival_time: Optional[datetime] = None

    # 航次状态
    status: VoyageStatus = VoyageStatus.PLANNED

    # 货载信息
    loaded_teu: float = 0.0
    discharged_teu: float = 0.0

    # 航次成本/收入
    voyage_revenue: float = 0.0
    voyage_cost: float = 0.0

    # 延误
    delay_hours: float = 0.0

    @classmethod
    def from_dict(cls, data: dict) -> "Voyage":
        return cls(
            vessel_imo=data["vessel_imo"],
            route_id=data["route_id"],
            voyage_number=data["voyage_number"],
            departure_port=data["departure_port"],
            departure_time=datetime.fromisoformat(data["departure_time"]),
            arrival_port=data["arrival_port"],
            arrival_time=datetime.fromisoformat(data["arrival_time"]) if data.get("arrival_time") else None,
            status=VoyageStatus[data.get("status", "PLANNED")],
            loaded_teu=data.get("loaded_teu", 0.0),
            discharged_teu=data.get("discharged_teu", 0.0),
            voyage_revenue=data.get("voyage_revenue", 0.0),
            voyage_cost=data.get("voyage_cost", 0.0),
            delay_hours=data.get("delay_hours", 0.0),
        )

    @property
    def is_active(self) -> bool:
        """航次是否进行中"""
        return self.status == VoyageStatus.IN_PROGRESS

    @property
    def is_closed(self) -> bool:
        """航次是否已完结"""
        return self.status in (VoyageStatus.COMPLETED, VoyageStatus.CANCELLED)

    def to_dict(self) -> dict:
        return {
            "vessel_imo": self.vessel_imo,
            "route_id": self.route_id,
            "voyage_number": self.voyage_number,
            "departure_port": self.departure_port,
            "arrival_port": self.arrival_port,
            "departure_time": self.departure_time.isoformat(),
            "arrival_time": self.arrival_time.isoformat() if self.arrival_time else None,
            "status": self.status.name,
            "loaded_teu": self.loaded_teu,
            "discharged_teu": self.discharged_teu,
            "voyage_revenue": self.voyage_revenue,
            "voyage_cost": self.voyage_cost,
            "delay_hours": self.delay_hours,
        }
