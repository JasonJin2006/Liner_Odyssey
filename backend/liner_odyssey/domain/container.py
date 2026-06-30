"""集装箱领域模型"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional


class ContainerType(Enum):
    DRY_20 = "20'GP"            # 20尺普箱
    DRY_40 = "40'GP"            # 40尺普箱
    HIGH_CUBE_40 = "40'HC"      # 40尺高箱
    REEFER_20 = "20'RF"         # 20尺冷箱
    REEFER_40 = "40'RF"         # 40尺冷箱
    OPEN_TOP_20 = "20'OT"       # 20尺开顶
    FLAT_RACK_20 = "20'FR"      # 20尺框架
    TANK_20 = "20'TK"           # 20尺罐箱


class ContainerStatus(Enum):
    EMPTY = "空箱"               # 空箱
    LOADED_IMPORT = "重箱-进口"   # 重箱-进口
    LOADED_EXPORT = "重箱-出口"   # 重箱-出口
    LOADED_TRANSIT = "重箱-中转"  # 重箱-中转
    IN_YARD = "在场"
    ON_VESSEL = "在船"
    IN_REPAIR = "维修"
    DEPOT = "堆场存放"


@dataclass
class Container:
    """集装箱"""
    id: str                         # 箱号 (ISO 6346)
    container_type: ContainerType   # 箱型
    status: ContainerStatus         # 状态
    owner: str = ""                 # 箱主
    tare_weight_kg: float = 0.0     # 自重 (kg)
    max_gross_weight_kg: float = 0.0  # 最大总重 (kg)
    payload_kg: float = 0.0         # 货重 (kg)

    # 位置追踪
    current_location_type: str = ""    # "vessel", "port", "depot"
    current_location_id: str = ""      # 当前所在船 IMO 或港口代码
    last_known_port: str = ""

    # 时间
    manufacture_date: Optional[datetime] = None
    last_inspection_date: Optional[datetime] = None
    next_inspection_date: Optional[datetime] = None

    # 成本
    daily_lease_rate: float = 0.0      # 日租金
    repair_cost: float = 0.0           # 累计维修成本

    # ISO 代码
    size_type_code: str = ""           # 箱型代码 (如 22G1)
    operator_code: str = ""            # 运营公司代码

    @property
    def teu_factor(self) -> float:
        """TEU 折算系数"""
        if self.container_type in (ContainerType.DRY_20, ContainerType.REEFER_20,
                                    ContainerType.OPEN_TOP_20, ContainerType.FLAT_RACK_20,
                                    ContainerType.TANK_20):
            return 1.0
        return 2.0

    @classmethod
    def from_dict(cls, data: dict) -> "Container":
        return cls(
            id=data["id"],
            container_type=ContainerType(data["container_type"]),
            status=ContainerStatus(data["status"]),
            owner=data.get("owner", ""),
            tare_weight_kg=data.get("tare_weight_kg", 0.0),
            max_gross_weight_kg=data.get("max_gross_weight_kg", 0.0),
            payload_kg=data.get("payload_kg", 0.0),
            current_location_type=data.get("current_location_type", ""),
            current_location_id=data.get("current_location_id", ""),
            last_known_port=data.get("last_known_port", ""),
            daily_lease_rate=data.get("daily_lease_rate", 0.0),
            repair_cost=data.get("repair_cost", 0.0),
            size_type_code=data.get("size_type_code", ""),
            operator_code=data.get("operator_code", ""),
        )

    def load_cargo(self, cargo_weight_kg: float) -> bool:
        """装载货物（累加货重）"""
        new_total = self.payload_kg + cargo_weight_kg
        max_cargo = self.max_gross_weight_kg - self.tare_weight_kg
        if new_total > max_cargo:
            return False
        self.payload_kg = new_total
        return True

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "container_type": self.container_type.value,
            "status": self.status.value,
            "owner": self.owner,
            "tare_weight_kg": self.tare_weight_kg,
            "max_gross_weight_kg": self.max_gross_weight_kg,
            "payload_kg": self.payload_kg,
            "teu_factor": self.teu_factor,
            "current_location_type": self.current_location_type,
            "current_location_id": self.current_location_id,
            "last_known_port": self.last_known_port,
            "daily_lease_rate": self.daily_lease_rate,
            "repair_cost": self.repair_cost,
            "size_type_code": self.size_type_code,
            "operator_code": self.operator_code,
        }


@dataclass
class ContainerInventory:
    """集装箱库存"""
    port_code: str
    empty_count_20: int = 0
    empty_count_40: int = 0
    loaded_count_20: int = 0
    loaded_count_40: int = 0
    repair_count: int = 0

    @property
    def total_teu(self) -> float:
        # 维修中箱不计入可用 TEU（但是计入总数以示存量）
        return (self.empty_count_20 + self.loaded_count_20) + \
               (self.empty_count_40 + self.loaded_count_40) * 2

    @property
    def empty_teu(self) -> float:
        return self.empty_count_20 + self.empty_count_40 * 2

    def has_empty(self, teu_needed: float, count: int = 1) -> bool:
        """检查是否有足够的空箱（支持混合 TEU 需求，如 teu_needed=3 需 1x20' + 1x40'）"""
        if teu_needed <= 1:
            return self.empty_count_20 >= count
        # 混合需求: 尽可能用 40' 箱，剩余用 20' 箱
        needed_40 = int(teu_needed // 2)
        needed_20 = int(teu_needed % 2)
        return self.empty_count_40 >= needed_40 * count and self.empty_count_20 >= needed_20 * count

    def take_empty(self, teu_factor: float, count: int = 1) -> bool:
        """提取空箱"""
        if teu_factor <= 1:
            if self.empty_count_20 < count:
                return False
            self.empty_count_20 -= count
        else:
            if self.empty_count_40 < count:
                return False
            self.empty_count_40 -= count
        return True

    @classmethod
    def from_dict(cls, data: dict) -> "ContainerInventory":
        return cls(
            port_code=data["port_code"],
            empty_count_20=data.get("empty_count_20", 0),
            empty_count_40=data.get("empty_count_40", 0),
            loaded_count_20=data.get("loaded_count_20", 0),
            loaded_count_40=data.get("loaded_count_40", 0),
            repair_count=data.get("repair_count", 0),
        )

    def return_empty(self, teu_factor: float, count: int = 1):
        """归还空箱"""
        if teu_factor <= 1:
            self.empty_count_20 += count
        else:
            self.empty_count_40 += count

    def to_dict(self) -> dict:
        return {
            "port_code": self.port_code,
            "total_teu": self.total_teu,
            "empty_teu": self.empty_teu,
            "empty_count_20": self.empty_count_20,
            "empty_count_40": self.empty_count_40,
            "loaded_count_20": self.loaded_count_20,
            "loaded_count_40": self.loaded_count_40,
            "repair_count": self.repair_count,
        }
