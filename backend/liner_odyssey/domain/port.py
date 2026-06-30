"""港口领域模型"""

import logging
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional

logger = logging.getLogger(__name__)


class PortRegion(Enum):
    """港口所属区域"""
    ASIA_NORTH = "东亚"           # 东北亚
    ASIA_SOUTHEAST = "东南亚"
    ASIA_SOUTH = "南亚"
    EUROPE_NORTH = "北欧"
    EUROPE_MEDITERRANEAN = "地中海"
    NORTH_AMERICA_WEST = "美西"
    NORTH_AMERICA_EAST = "美东"
    NORTH_AMERICA_GULF = "美湾"
    SOUTH_AMERICA = "南美"
    AFRICA_WEST = "西非"
    AFRICA_EAST = "东非"
    MIDDLE_EAST = "中东"
    OCEANIA = "大洋洲"


class BerthType(Enum):
    CONTAINER = "集装箱"
    MULTIPURPOSE = "多用途"
    BULK = "散货"
    RORO = "滚装"


@dataclass
class Berth:
    """泊位"""
    id: str
    name: str
    berth_type: BerthType
    length_m: float
    depth_m: float
    max_vessel_size_teu: float    # 可容纳最大船舶 TEU
    crane_count: int = 0           # 岸桥数量
    crane_efficiency: float = 25.0  # 单桥效率 (move/hour)
    is_available: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> "Berth":
        return cls(
            id=data["id"],
            name=data["name"],
            berth_type=BerthType(data["berth_type"]),
            length_m=data["length_m"],
            depth_m=data["depth_m"],
            max_vessel_size_teu=data["max_vessel_size_teu"],
            crane_count=data.get("crane_count", 0),
            crane_efficiency=data.get("crane_efficiency", 25.0),
            is_available=data.get("is_available", True),
        )

    @property
    def max_throughput_moves_per_hour(self) -> int:
        """最大每小时装卸箱量"""
        return self.crane_count * round(self.crane_efficiency)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "berth_type": self.berth_type.value,
            "length_m": self.length_m,
            "depth_m": self.depth_m,
            "max_vessel_size_teu": self.max_vessel_size_teu,
            "crane_count": self.crane_count,
            "crane_efficiency": self.crane_efficiency,
            "is_available": self.is_available,
            "max_throughput_moves_per_hour": self.max_throughput_moves_per_hour,
        }


@dataclass
class Port:
    """港口"""
    code: str                     # 港口代码 (UN/LOCODE 5字母)
    name: str                     # 港口名称
    latitude: float                # 纬度
    longitude: float               # 经度
    name_cn: str = ""             # 中文名称
    region: PortRegion = PortRegion.ASIA_NORTH
    country: str = ""             # 国家

    # 基础设施
    berths: list[Berth] = field(default_factory=list)
    total_berths: int = 0
    max_draft_m: float = 15.0     # 最大水深 (m)
    yard_capacity_teu: int = 0    # 堆场容量

    # 运营参数
    dwell_time_hours: float = 72.0     # 集装箱平均停留时间 (小时)
    truck_turn_time_min: float = 30.0   # 集卡周转时间 (分钟)

    # 费收
    port_charge_per_move: float = 150.0      # 单次操作费 ($/move)
    berth_charge_per_hour: float = 500.0     # 泊位费 ($/hour)
    pilotage_charge: float = 2000.0          # 引航费
    towage_charge: float = 3000.0            # 拖轮费

    # 效率指标
    avg_moves_per_hour_per_crane: float = 25.0  # 单桥平均效率
    berth_productivity_moves_per_hour: int = 0  # 泊位效率
    congestion_factor: float = 1.0              # 拥堵系数 (>1 = 拥堵)

    # 腹地信息
    hinterland_population: int = 0        # 腹地人口
    hinterland_gdp_billion: float = 0.0   # 腹地 GDP (十亿)
    rail_connectivity: bool = False       # 铁路连接
    road_connectivity: bool = False       # 公路连接

    # 航线信息
    connected_routes: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Port":
        berths = [Berth.from_dict(b) for b in data.get("berths", [])]
        return cls(
            code=data["code"],
            name=data["name"],
            latitude=data["latitude"],
            longitude=data["longitude"],
            name_cn=data.get("name_cn", ""),
            region=PortRegion(data.get("region", "东亚")),
            country=data.get("country", ""),
            berths=berths,
            total_berths=data.get("total_berths", len(berths)),
            max_draft_m=data.get("max_draft_m", 15.0),
            yard_capacity_teu=data.get("yard_capacity_teu", 0),
            dwell_time_hours=data.get("dwell_time_hours", 72.0),
            truck_turn_time_min=data.get("truck_turn_time_min", 30.0),
            port_charge_per_move=data.get("port_charge_per_move", 150.0),
            berth_charge_per_hour=data.get("berth_charge_per_hour", 500.0),
            pilotage_charge=data.get("pilotage_charge", 2000.0),
            towage_charge=data.get("towage_charge", 3000.0),
            avg_moves_per_hour_per_crane=data.get("avg_moves_per_hour_per_crane", 25.0),
            berth_productivity_moves_per_hour=data.get("berth_productivity_moves_per_hour", 0),
            congestion_factor=data.get("congestion_factor", 1.0),
            hinterland_population=data.get("hinterland_population", 0),
            hinterland_gdp_billion=data.get("hinterland_gdp_billion", 0.0),
            rail_connectivity=data.get("rail_connectivity", False),
            road_connectivity=data.get("road_connectivity", False),
            connected_routes=data.get("connected_routes", []),
        )

    def __post_init__(self):
        if self.total_berths == 0:
            self.total_berths = len(self.berths)
        if self.berth_productivity_moves_per_hour == 0 and self.berths:
            # 港口总装卸能力 = 所有泊位吞吐量之和（多个泊位并行作业）
            self.berth_productivity_moves_per_hour = sum(
                b.max_throughput_moves_per_hour for b in self.berths
            )

    def effective_moves_per_hour(self) -> float:
        """考虑拥堵的实际装卸效率"""
        factor = self.congestion_factor if self.congestion_factor > 0 else 1.0
        return self.berth_productivity_moves_per_hour / factor

    def get_berth_for_vessel(self, vessel_teu: float, vessel_draft_m: float = 0.0,
                             berth_type: Optional[BerthType] = None) -> Optional[Berth]:
        """为船舶找到合适的泊位

        参数:
            vessel_teu: 船舶 TEU 容量
            vessel_draft_m: 船舶吃水 (m)，0 表示忽略吃水检查
            berth_type: 要求的泊位类型。None 表示默认筛选集装箱/多用途泊位
        """
        valid_types = {BerthType.CONTAINER, BerthType.MULTIPURPOSE}
        target_types = {berth_type} if berth_type else valid_types
        suitable = [
            b for b in self.berths
            if b.max_vessel_size_teu >= vessel_teu
            and b.is_available
            and (vessel_draft_m <= 0 or b.depth_m >= vessel_draft_m)
            and b.berth_type in target_types
        ]
        return suitable[0] if suitable else None

    def calculate_handling_time(self, moves: int) -> float:
        """计算装卸时间（小时）"""
        eff = self.effective_moves_per_hour()
        if eff <= 0:
            logger.warning("港口 %s 有效装卸效率为 0，无法计算装卸时间", self.code)
            return float("inf")
        return moves / eff

    def calculate_port_charges(self, moves: int, hours_at_berth: float) -> dict:
        """计算港口费用"""
        safe_moves = max(0, moves)
        safe_hours = max(0, hours_at_berth)
        return {
            "stevedore": safe_moves * self.port_charge_per_move,
            "berth": safe_hours * self.berth_charge_per_hour,
            "pilotage": self.pilotage_charge if safe_moves > 0 else 0,
            "towage": self.towage_charge if safe_moves > 0 else 0,
        }

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "name": self.name,
            "name_cn": self.name_cn,
            "region": self.region.value,
            "country": self.country,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "total_berths": self.total_berths,
            "max_draft_m": self.max_draft_m,
            "yard_capacity_teu": self.yard_capacity_teu,
            "berths": [b.to_dict() for b in self.berths],
            "dwell_time_hours": self.dwell_time_hours,
            "truck_turn_time_min": self.truck_turn_time_min,
            "port_charge_per_move": self.port_charge_per_move,
            "berth_charge_per_hour": self.berth_charge_per_hour,
            "pilotage_charge": self.pilotage_charge,
            "towage_charge": self.towage_charge,
            "avg_moves_per_hour_per_crane": self.avg_moves_per_hour_per_crane,
            "berth_productivity_moves_per_hour": self.berth_productivity_moves_per_hour,
            "congestion_factor": self.congestion_factor,
            "hinterland_population": self.hinterland_population,
            "hinterland_gdp_billion": self.hinterland_gdp_billion,
            "rail_connectivity": self.rail_connectivity,
            "road_connectivity": self.road_connectivity,
            "connected_routes": self.connected_routes,
        }
