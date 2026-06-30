"""燃油管理领域模型"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional


class FuelType(Enum):
    VLSFO = "VLSFO"        # 极低硫燃料油 (0.5%)
    HFO = "HFO"             # 高硫燃料油 (3.5%)
    MGO = "MGO"             # 船用轻柴油
    LNG = "LNG"             # 液化天然气
    METHANOL = "甲醇"       # 甲醇燃料


@dataclass
class BunkerPrice:
    """燃油价格"""
    port_code: str
    fuel_type: FuelType
    price_per_ton: float           # 美元/吨
    available: bool = True
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        if self.updated_at is None:
            self.updated_at = datetime.now()

    @classmethod
    def from_dict(cls, data: dict) -> "BunkerPrice":
        return cls(
            port_code=data["port"],
            fuel_type=FuelType(data["fuel_type"]),
            price_per_ton=data["price"],
            available=data.get("available", True),
            updated_at=datetime.fromisoformat(data["updated_at"]) if data.get("updated_at") else datetime.now(),
        )

    def to_dict(self) -> dict:
        return {
            "port": self.port_code,
            "fuel_type": self.fuel_type.value,
            "price": self.price_per_ton,
            "available": self.available,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


@dataclass
class BunkerTank:
    """燃油舱"""
    fuel_type: FuelType
    capacity_tons: float           # 容量
    current_level_tons: float      # 当前油量
    min_operating_level: float     # 最低操作油量
    rob_on_arrival: float = 0.0    # 到港剩余 (Remeasurement On Board)

    @classmethod
    def from_dict(cls, data: dict) -> "BunkerTank":
        return cls(
            fuel_type=FuelType(data["fuel_type"]),
            capacity_tons=data["capacity_tons"],
            current_level_tons=data["current_level_tons"],
            min_operating_level=data["min_operating_level"],
            rob_on_arrival=data.get("rob_on_arrival", 0.0),
        )

    def to_dict(self) -> dict:
        return {
            "fuel_type": self.fuel_type.value,
            "capacity_tons": self.capacity_tons,
            "current_level_tons": self.current_level_tons,
            "min_operating_level": self.min_operating_level,
            "rob_on_arrival": self.rob_on_arrival,
        }

    @property
    def fill_ratio(self) -> float:
        """油舱填充率"""
        return self.current_level_tons / self.capacity_tons if self.capacity_tons > 0 else 0.0

    @property
    def can_bunker(self) -> bool:
        """是否可以加油"""
        return self.current_level_tons < self.capacity_tons

    def bunker_space(self) -> float:
        """剩余加油空间"""
        return self.capacity_tons - self.current_level_tons

    def consume(self, tons: float) -> float:
        """消耗燃油，返回实际消耗量"""
        if tons <= 0:
            return 0.0
        available = max(0, self.current_level_tons - self.min_operating_level)
        actual = min(tons, available)
        self.current_level_tons -= actual
        return actual

    def refill(self, tons: float) -> float:
        """加油，返回实际加油量（负值或零返回 0）"""
        if tons <= 0:
            return 0.0
        space = self.bunker_space()
        actual = min(tons, space)
        self.current_level_tons += actual
        return actual


@dataclass
class BunkerManagement:
    """船舶燃油管理"""
    vessel_imo: str
    tanks: list[BunkerTank] = field(default_factory=list)
    last_bunker_port: Optional[str] = None
    last_bunker_date: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: dict) -> "BunkerManagement":
        tanks = [BunkerTank.from_dict(t) for t in data.get("tanks", [])]
        return cls(
            vessel_imo=data["vessel_imo"],
            tanks=tanks,
            last_bunker_port=data.get("last_bunker_port"),
            last_bunker_date=datetime.fromisoformat(data["last_bunker_date"]) if data.get("last_bunker_date") else None,
        )

    def to_dict(self) -> dict:
        return {
            "vessel_imo": self.vessel_imo,
            "tanks": [t.to_dict() for t in self.tanks],
            "last_bunker_port": self.last_bunker_port,
            "last_bunker_date": self.last_bunker_date.isoformat() if self.last_bunker_date else None,
            "total_fuel_onboard": self.total_fuel_onboard(),
            "total_capacity": self.total_capacity(),
        }

    def total_fuel_onboard(self) -> float:
        """总燃油量"""
        return sum(t.current_level_tons for t in self.tanks)

    def total_capacity(self) -> float:
        """总容量"""
        return sum(t.capacity_tons for t in self.tanks)

    def can_reach_next_port(self, distance_nm: float, speed_knots: float,
                             consumption_func) -> bool:
        """
        判断剩余油量能否到达下一个港口

        Args:
            distance_nm: 到下一个港口的距离
            speed_knots: 计划航速
            consumption_func: 油耗计算函数 (speed) -> tons/day
        """
        if speed_knots <= 0 or distance_nm <= 0:
            return False
        daily_consumption = consumption_func(speed_knots)
        if daily_consumption <= 0:
            return True  # 无油耗则默认能到
        hours = distance_nm / speed_knots
        needed = daily_consumption * hours / 24
        return self.total_fuel_onboard() > needed * 1.15  # 15% 安全裕度

    def bunkering_decision(self, current_prices: list[BunkerPrice]) -> list[dict]:
        """
        加油决策建议

        返回加油建议列表（dict 格式，后续可升级为 BunkeringAdvice 数据类）

        每条建议结构:
        {
            "tank_fuel_type": str,
            "recommended_port": str,
            "current_level": float,
            "to_bunker": float,
            "price_per_ton": float,
        }
        """
        advice = []
        for tank in self.tanks:
            if tank.fill_ratio < 0.3:
                port_prices = [p for p in current_prices if p.fuel_type == tank.fuel_type]
                if port_prices:
                    best = min(port_prices, key=lambda p: p.price_per_ton)
                    advice.append({
                        "tank_fuel_type": tank.fuel_type.value,
                        "recommended_port": best.port_code,
                        "current_level": tank.current_level_tons,
                        "to_bunker": tank.bunker_space(),
                        "price_per_ton": best.price_per_ton,
                    })
        return advice
