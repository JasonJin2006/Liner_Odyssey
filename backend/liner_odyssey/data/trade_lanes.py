"""贸易流量数据 - 主要贸易航线的货流模式"""

from dataclasses import dataclass, field
from typing import Optional
from ..domain.cargo import CargoType


@dataclass
class TradeLane:
    """贸易航线流量定义"""
    id: str
    origin_region: str          # 起运地
    destination_region: str     # 目的地
    annual_volume_teu: float    # 年运量 (TEU)
    avg_freight_rate: float     # 平均运价 ($/TEU)
    direction_imbalance: float  # 方向不平衡系数 (去程/回程)
    cargo_mix: dict[CargoType, float] = field(default_factory=dict)  # 货源构成
    growth_rate: float = 0.03   # 年增长率
    seasonality_factor: float = 1.0  # 季节性系数
    description: str = ""

    def monthly_volume_teu(self, month: int) -> float:
        """按月分配货量（考虑季节性）"""
        base = self.annual_volume_teu / 12.0

        # 季节性波动: 春节前后为低点 (2月), 旺季在8-10月
        seasonal = 1.0 + 0.2 * (
            -1.0 if month in (1, 2)
            else 0.5 if month in (8, 9, 10)
            else 0.0
        )
        return base * seasonal


def load_default_trade_lanes() -> list[TradeLane]:
    """加载默认贸易航线流量数据"""
    return [
        # === 主要东西向干线 ===
        TradeLane(
            id="FAE", origin_region="东亚", destination_region="北欧",
            annual_volume_teu=18_000_000,
            avg_freight_rate=1800.0,
            direction_imbalance=1.4,  # 去程 > 回程
            cargo_mix={
                CargoType.GENERAL: 0.25,
                CargoType.HIGH_VALUE: 0.30,
                CargoType.REFRIGERATED: 0.10,
                CargoType.PROJECT: 0.05,
                CargoType.BULK: 0.30,
            },
            description="亚洲至北欧 (远东-欧洲)",
        ),
        TradeLane(
            id="FAM", origin_region="东亚", destination_region="地中海",
            annual_volume_teu=6_000_000,
            avg_freight_rate=1700.0,
            direction_imbalance=1.5,
            cargo_mix={
                CargoType.GENERAL: 0.30,
                CargoType.HIGH_VALUE: 0.20,
                CargoType.REFRIGERATED: 0.15,
                CargoType.PROJECT: 0.10,
                CargoType.BULK: 0.25,
            },
            description="亚洲至地中海 (远东-地中海)",
        ),
        TradeLane(
            id="FPW", origin_region="东亚", destination_region="美西",
            annual_volume_teu=22_000_000,
            avg_freight_rate=2500.0,
            direction_imbalance=1.8,
            cargo_mix={
                CargoType.GENERAL: 0.20,
                CargoType.HIGH_VALUE: 0.40,
                CargoType.REFRIGERATED: 0.05,
                CargoType.DANGEROUS: 0.05,
                CargoType.BULK: 0.30,
            },
            description="亚洲至美西 (跨太平洋)",
        ),
        TradeLane(
            id="FPE", origin_region="东亚", destination_region="美东",
            annual_volume_teu=8_000_000,
            avg_freight_rate=3500.0,
            direction_imbalance=1.6,
            cargo_mix={
                CargoType.GENERAL: 0.20,
                CargoType.HIGH_VALUE: 0.45,
                CargoType.REFRIGERATED: 0.08,
                CargoType.BULK: 0.27,
            },
            growth_rate=0.04,
            description="亚洲至美东 (经巴拿马/苏伊士)",
        ),
        # === 跨大西洋 ===
        TradeLane(
            id="TAW", origin_region="北欧", destination_region="美东",
            annual_volume_teu=4_000_000,
            avg_freight_rate=1200.0,
            direction_imbalance=1.2,
            cargo_mix={
                CargoType.GENERAL: 0.30,
                CargoType.HIGH_VALUE: 0.35,
                CargoType.REFRIGERATED: 0.05,
                CargoType.PROJECT: 0.10,
                CargoType.BULK: 0.20,
            },
            description="欧洲至美东 (跨大西洋西行)",
        ),
        # === 亚洲区域内 ===
        TradeLane(
            id="IAE", origin_region="东亚", destination_region="东南亚",
            annual_volume_teu=15_000_000,
            avg_freight_rate=500.0,
            direction_imbalance=1.1,
            cargo_mix={
                CargoType.GENERAL: 0.35,
                CargoType.HIGH_VALUE: 0.20,
                CargoType.REFRIGERATED: 0.10,
                CargoType.PROJECT: 0.05,
                CargoType.BULK: 0.30,
            },
            description="东亚至东南亚 (亚洲区域内)",
        ),
        TradeLane(
            id="IEA", origin_region="东南亚", destination_region="东亚",
            annual_volume_teu=13_000_000,
            avg_freight_rate=450.0,
            direction_imbalance=0.9,
            cargo_mix={
                CargoType.GENERAL: 0.30,
                CargoType.HIGH_VALUE: 0.15,
                CargoType.REFRIGERATED: 0.20,
                CargoType.BULK: 0.35,
            },
            description="东南亚至东亚 (回程)",
        ),
        # === 南南贸易 ===
        TradeLane(
            id="SE", origin_region="东南亚", destination_region="南美",
            annual_volume_teu=3_000_000,
            avg_freight_rate=2000.0,
            direction_imbalance=1.3,
            cargo_mix={
                CargoType.GENERAL: 0.25,
                CargoType.REFRIGERATED: 0.30,
                CargoType.PROJECT: 0.15,
                CargoType.BULK: 0.30,
            },
            description="东南亚至南美",
        ),
        # === 非洲 ===
        TradeLane(
            id="EA", origin_region="北欧", destination_region="西非",
            annual_volume_teu=2_000_000,
            avg_freight_rate=1500.0,
            direction_imbalance=1.4,
            cargo_mix={
                CargoType.GENERAL: 0.30,
                CargoType.PROJECT: 0.25,
                CargoType.HIGH_VALUE: 0.10,
                CargoType.REFRIGERATED: 0.10,
                CargoType.BULK: 0.25,
            },
            description="欧洲至西非",
        ),
    ]


def load_default_trade_lanes_dict() -> dict[str, TradeLane]:
    """按ID索引的字典"""
    return {t.id: t for t in load_default_trade_lanes()}


# 典型贸易航线的港口配对
PORT_PAIRINGS: dict[str, list[tuple[str, str]]] = {
    "FAE": [("CNSHA", "NLRTM"), ("CNSHA", "DEHAM"), ("CNNGB", "NLRTM"), ("CNSNZ", "BEANR")],
    "FAM": [("CNSHA", "GRPIR"), ("CNNGB", "GRPIR")],
    "FPW": [("CNSNZ", "USLAX"), ("CNSHA", "USLAX"), ("CNNGB", "USLGB")],
    "FPE": [("CNSHA", "USNYC"), ("KRPUS", "USNYC"), ("CNSHA", "USSAV")],
    "IAE": [("CNSHA", "SGSIN"), ("CNSNZ", "SGSIN"), ("CNNGB", "IDJKT"), ("HKHKG", "SGSIN")],
    "IEA": [("SGSIN", "CNSHA"), ("MYPKG", "CNSNZ")],
    "TAW": [("NLRTM", "USNYC"), ("DEHAM", "USNYC"), ("FRLEH", "USSAV"), ("BEANR", "USNYC")],
    "SE": [("SGSIN", "BRSSZ")],
    "EA": [("NLRTM", "ZADUR")],
}
