"""舱位管理领域模型"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional


class SlotStatus(Enum):
    AVAILABLE = "可用"
    BOOKED = "已预订"
    ALLOCATED = "已配舱"
    LOADED = "已装船"
    BLOCKED = "已锁定"
    PROTECTED = "已保留"  # 长期合同保留位


class SlotCategory(Enum):
    """舱位类别"""
    PREMIUM = "Premium"      #  Premium 舱位（即期高价）
    STANDARD = "Standard"    # 标准舱位
    ECONOMY = "Economy"      # 经济舱位（低价/长期合同）
    PROTECTED = "Protected"  # 预留舱位（联盟/大客户）
    REEFER = "Reefer"        # 冷藏舱位


@dataclass
class Slot:
    """舱位"""
    id: str
    vessel_imo: str
    voyage_id: str
    route_id: str
    origin_port: str
    destination_port: str
    category: SlotCategory = SlotCategory.STANDARD
    teu_capacity: float = 1.0
    status: SlotStatus = SlotStatus.AVAILABLE

    # 定价
    base_price: float = 0.0
    current_price: float = 0.0
    dynamic_price: bool = False  # 是否动态定价

    # 分配信息
    booked_by: Optional[str] = None
    booking_id: Optional[str] = None
    allocated_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: dict) -> "Slot":
        return cls(
            id=data["id"],
            vessel_imo=data["vessel_imo"],
            voyage_id=data["voyage_id"],
            route_id=data["route_id"],
            origin_port=data["origin_port"],
            destination_port=data["destination_port"],
            category=SlotCategory(data.get("category", "Standard")),
            teu_capacity=data.get("teu_capacity", 1.0),
            status=SlotStatus(data.get("status", "可用")),
            base_price=data.get("base_price", 0.0),
            current_price=data.get("current_price", 0.0),
            dynamic_price=data.get("dynamic_price", False),
            booked_by=data.get("booked_by"),
            booking_id=data.get("booking_id"),
            allocated_at=datetime.fromisoformat(data["allocated_at"]) if data.get("allocated_at") else None,
        )

    def is_available_for_booking(self) -> bool:
        """是否可预订"""
        return self.status in (SlotStatus.AVAILABLE, SlotStatus.PROTECTED)

    def book(self, booking_id: str, customer: str,
             allocated_at: Optional[datetime] = None) -> bool:
        """预订舱位

        Args:
            booking_id: 订舱编号
            customer: 客户名称
            allocated_at: 订舱时间（默认当前时间，测试时可传入固定时间）
        """
        if not self.is_available_for_booking():
            return False
        self.status = SlotStatus.BOOKED
        self.booking_id = booking_id
        self.booked_by = customer
        self.allocated_at = allocated_at if allocated_at is not None else datetime.now()
        return True

    def release(self):
        """释放舱位"""
        self.status = SlotStatus.AVAILABLE
        self.booking_id = None
        self.booked_by = None
        self.allocated_at = None

    def load(self) -> bool:
        """确认装船"""
        if self.status != SlotStatus.BOOKED:
            return False
        self.status = SlotStatus.LOADED
        return True

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "vessel_imo": self.vessel_imo,
            "voyage_id": self.voyage_id,
            "route_id": self.route_id,
            "origin_port": self.origin_port,
            "destination_port": self.destination_port,
            "category": self.category.value,
            "teu_capacity": self.teu_capacity,
            "status": self.status.value,
            "base_price": self.base_price,
            "current_price": self.current_price,
            "dynamic_price": self.dynamic_price,
            "booked_by": self.booked_by,
            "booking_id": self.booking_id,
            "allocated_at": self.allocated_at.isoformat() if self.allocated_at else None,
        }


@dataclass
class SlotPool:
    """舱位池 - 管理一条航线的所有可用舱位"""
    route_id: str
    voyage_id: str
    vessel_imo: str
    total_capacity_teu: float
    slots: list[Slot] = field(default_factory=list)

    # 已分配统计
    booked_teu: float = 0.0
    loaded_teu: float = 0.0
    rolled_over_teu: float = 0.0

    # 分段容量
    leg_capacity: dict[tuple[str, str], float] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "SlotPool":
        slots = [Slot.from_dict(s) for s in data.get("slots", [])]
        leg_capacity_raw = data.get("leg_capacity", {})
        leg_capacity = {}
        for k, v in leg_capacity_raw.items():
            if isinstance(k, tuple):
                leg_capacity[k] = v
            elif isinstance(k, str):
                # 如果是字符串 key 如 "('CNSHA','SGSIN')"，尝试 eval
                try:
                    import ast
                    leg_capacity[ast.literal_eval(k)] = v
                except (ValueError, SyntaxError):
                    pass
        return cls(
            route_id=data["route_id"],
            voyage_id=data["voyage_id"],
            vessel_imo=data["vessel_imo"],
            total_capacity_teu=data["total_capacity_teu"],
            slots=slots,
            booked_teu=data.get("booked_teu", 0.0),
            loaded_teu=data.get("loaded_teu", 0.0),
            rolled_over_teu=data.get("rolled_over_teu", 0.0),
            leg_capacity=leg_capacity,
        )

    @property
    def available_teu(self) -> float:
        """剩余可用舱位"""
        return self.total_capacity_teu - self.booked_teu

    @property
    def utilization_rate(self) -> float:
        """利用率"""
        return self.booked_teu / self.total_capacity_teu if self.total_capacity_teu > 0 else 0.0

    def find_available_slot(self, origin: str, destination: str,
                             teu: float = 1.0, category: Optional[SlotCategory] = None) -> Optional[Slot]:
        """查找可用舱位"""
        for slot in self.slots:
            if (slot.is_available_for_booking() and
                slot.origin_port == origin and
                slot.destination_port == destination and
                slot.teu_capacity >= teu):
                if category is None or slot.category == category:
                    return slot
        return None

    def check_leg_availability(self, origin: str, destination: str, teu: float) -> bool:
        """检查某个航段是否有足够容量"""
        key = (origin, destination)
        used = self.leg_capacity.get(key, 0)
        return used + teu <= self.total_capacity_teu

    def allocate_slot(self, slot: Slot, booking_id: str, customer: str,
                      allocated_at: Optional[datetime] = None) -> bool:
        """分配舱位"""
        success = slot.book(booking_id, customer, allocated_at)
        if success:
            self.booked_teu += slot.teu_capacity
        return success

    def release_slot(self, slot: Slot) -> bool:
        """释放舱位（取消预订），减少 booked_teu 统计"""
        if slot.status != SlotStatus.BOOKED:
            return False
        self.booked_teu -= slot.teu_capacity
        if self.booked_teu < 0:
            self.booked_teu = 0.0
        slot.release()
        return True

    def to_dict(self) -> dict:
        return {
            "route_id": self.route_id,
            "voyage_id": self.voyage_id,
            "vessel_imo": self.vessel_imo,
            "total_capacity_teu": self.total_capacity_teu,
            "booked_teu": self.booked_teu,
            "loaded_teu": self.loaded_teu,
            "rolled_over_teu": self.rolled_over_teu,
            "available_teu": self.available_teu,
            "utilization": round(self.utilization_rate * 100, 1),
            "slot_count": len(self.slots),
            "slots": [s.to_dict() for s in self.slots],
        }
