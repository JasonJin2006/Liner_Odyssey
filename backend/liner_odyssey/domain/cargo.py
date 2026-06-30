"""货物领域模型"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Optional


class CargoType(Enum):
    GENERAL = "普货"            # 一般货物
    HIGH_VALUE = "高价值"       # 高价值货物
    REEFER = "冷藏"            # 冷藏货物（别名：REFRIGERATED）
    REFRIGERATED = "冷藏"       # REFRIGERATED 别名
    DANGEROUS = "危险品"       # 危险品
    OVERSIZE = "超尺寸"        # 超尺寸货物
    PROJECT = "项目货物"       # 项目货物
    BULK = "散货"              # 散货


class BookingStatus(Enum):
    REQUESTED = "已申请"
    CONFIRMED = "已确认"
    ALLOCATED = "已配舱"
    LOADED = "已装船"
    DISCHARGED = "已卸船"
    DELIVERED = "已交付"
    CANCELLED = "已取消"
    ROLLED_OVER = "已甩柜"


@dataclass
class Cargo:
    """货物"""
    id: str
    cargo_type: CargoType
    description: str = ""
    weight_kg: float = 0.0          # 重量
    volume_cbm: float = 0.0         # 体积
    teu_required: float = 1.0       # 所需 TEU
    container_type: str = "20'GP"   # 所需箱型

    # 危险品信息
    imdg_class: Optional[str] = None    # IMDG 危险品等级
    un_no: Optional[str] = None         # UN 编号

    # 货物价值
    cargo_value: float = 0.0            # 货值 ($)
    freight_rate_per_teu: float = 0.0   # 每 TEU 运费 ($)
    is_d2d: bool = False                # 是否门到门

    @classmethod
    def from_dict(cls, data: dict) -> "Cargo":
        return cls(
            id=data["id"],
            cargo_type=CargoType(data["cargo_type"]),
            description=data.get("description", ""),
            weight_kg=data.get("weight_kg", 0.0),
            volume_cbm=data.get("volume_cbm", 0.0),
            teu_required=data.get("teu_required", 1.0),
            container_type=data.get("container_type", "20'GP"),
            imdg_class=data.get("imdg_class"),
            un_no=data.get("un_no"),
            cargo_value=data.get("cargo_value", 0.0),
            freight_rate_per_teu=data.get("freight_rate_per_teu", 0.0),
            is_d2d=data.get("is_d2d", False),
        )

    def freight_revenue(self) -> float:
        """运费收入"""
        return self.teu_required * self.freight_rate_per_teu

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "cargo_type": self.cargo_type.value,
            "description": self.description,
            "weight_kg": self.weight_kg,
            "volume_cbm": self.volume_cbm,
            "teu_required": self.teu_required,
            "container_type": self.container_type,
            "imdg_class": self.imdg_class,
            "un_no": self.un_no,
            "cargo_value": self.cargo_value,
            "freight_rate_per_teu": self.freight_rate_per_teu,
            "is_d2d": self.is_d2d,
            "freight_revenue": self.freight_revenue(),
        }


@dataclass
class Booking:
    """订舱"""
    id: str
    cargo: Cargo
    shipper: str                    # 发货人
    consignee: str                  # 收货人

    # 起运港和目的港
    origin_port: str
    destination_port: str

    # 时间窗
    cut_off_time: datetime               # 截关时间
    earliest_sailing: datetime            # 最早可开航
    latest_arrival: datetime              # 最晚需到港

    # 希望装船的航线/船舶
    preferred_route_id: Optional[str] = None
    preferred_vessel_imo: Optional[str] = None

    # 状态
    status: BookingStatus = BookingStatus.REQUESTED
    created_at: datetime = field(default_factory=datetime.now)
    confirmed_at: Optional[datetime] = None

    # 配船信息
    allocated_vessel_imo: Optional[str] = None
    allocated_voyage: Optional[str] = None
    allocated_slot_id: Optional[str] = None

    # 运费
    total_freight: float = 0.0           # 总运费
    surcharges: dict = field(default_factory=dict)  # 附加费

    # 货柜
    container_ids: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Booking":
        return cls(
            id=data["id"],
            cargo=Cargo.from_dict(data["cargo"]),
            shipper=data["shipper"],
            consignee=data["consignee"],
            origin_port=data["origin_port"],
            destination_port=data["destination_port"],
            cut_off_time=datetime.fromisoformat(data["cut_off_time"]),
            earliest_sailing=datetime.fromisoformat(data["earliest_sailing"]),
            latest_arrival=datetime.fromisoformat(data["latest_arrival"]),
            preferred_route_id=data.get("preferred_route_id"),
            preferred_vessel_imo=data.get("preferred_vessel_imo"),
            status=BookingStatus(data.get("status", "已申请")),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.now(),
            confirmed_at=datetime.fromisoformat(data["confirmed_at"]) if data.get("confirmed_at") else None,
            allocated_vessel_imo=data.get("allocated_vessel_imo"),
            allocated_voyage=data.get("allocated_voyage"),
            allocated_slot_id=data.get("allocated_slot_id"),
            total_freight=data.get("total_freight", 0.0),
            surcharges=data.get("surcharges", {}),
            container_ids=data.get("container_ids", []),
        )

    def is_on_time(self, arrival_date: datetime) -> bool:
        """检查预计到港时间是否满足 time window

        海运中时间约束是到港时间必须落在最早可开航与最晚需到港之间。
        需要传入预计到港时间（arrival_date），与 earliest_sailing（最早可开航）
        和 latest_arrival（最晚需到港）进行比较。
        """
        return self.earliest_sailing <= arrival_date <= self.latest_arrival

    def calculate_total_charge(self) -> float:
        """计算总费用"""
        base = self.total_freight
        surcharge_total = sum(self.surcharges.values())
        return base + surcharge_total

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "cargo": self.cargo.to_dict(),
            "shipper": self.shipper,
            "consignee": self.consignee,
            "origin_port": self.origin_port,
            "destination_port": self.destination_port,
            "cut_off_time": self.cut_off_time.isoformat(),
            "earliest_sailing": self.earliest_sailing.isoformat(),
            "latest_arrival": self.latest_arrival.isoformat(),
            "status": self.status.value,
            "preferred_route_id": self.preferred_route_id,
            "preferred_vessel_imo": self.preferred_vessel_imo,
            "allocated_vessel_imo": self.allocated_vessel_imo,
            "allocated_voyage": self.allocated_voyage,
            "allocated_slot_id": self.allocated_slot_id,
            "total_freight": self.total_freight,
            "surcharges": self.surcharges,
            "total_charge": self.calculate_total_charge(),
            "container_count": len(self.container_ids),
            "container_ids": self.container_ids,
            "created_at": self.created_at.isoformat(),
            "confirmed_at": self.confirmed_at.isoformat() if self.confirmed_at else None,
        }
