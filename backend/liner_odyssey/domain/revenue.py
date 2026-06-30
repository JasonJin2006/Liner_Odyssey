"""收入计算领域模型"""

from dataclasses import dataclass
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .cargo import Booking
    from .cost import CostBreakdown, TYPE_CHECKING

if TYPE_CHECKING:
    from .cargo import Booking


@dataclass
class RevenueBreakdown:
    """收入明细"""
    # 运费
    ocean_freight: float = 0.0           # 海运运费
    thc_origin: float = 0.0              # 起运港 THC
    thc_destination: float = 0.0         # 目的港 THC

    # 附加费
    bunker_surcharge: float = 0.0        # BAF 燃油附加费
    currency_surcharge: float = 0.0      # CAF 货币附加费
    peak_season_surcharge: float = 0.0   # PSS 旺季附加费
    congestion_surcharge: float = 0.0    # 拥堵附加费
    war_risk_surcharge: float = 0.0      # 战争风险附加费
    security_surcharge: float = 0.0      # 安全附加费

    # 其他收入
    demurrage_income: float = 0.0        # 滞箱费
    detention_income: float = 0.0        # 滞留费
    documentation_fee: float = 0.0       # 文件费

    @property
    def total_freight(self) -> float:
        """总运费"""
        return (self.ocean_freight + self.thc_origin + self.thc_destination +
                self.bunker_surcharge + self.currency_surcharge +
                self.peak_season_surcharge + self.congestion_surcharge +
                self.war_risk_surcharge + self.security_surcharge)

    @property
    def total_revenue(self) -> float:
        """总收入"""
        return self.total_freight + self.demurrage_income + \
            self.detention_income + self.documentation_fee

    @classmethod
    def from_dict(cls, data: dict) -> "RevenueBreakdown":
        surcharges = data.get("surcharges", {})
        other = data.get("other", {})
        return cls(
            ocean_freight=data.get("ocean_freight", 0.0),
            thc_origin=data.get("thc_origin", 0.0),
            thc_destination=data.get("thc_destination", 0.0),
            bunker_surcharge=surcharges.get("baf", data.get("bunker_surcharge", 0.0)),
            currency_surcharge=surcharges.get("caf", data.get("currency_surcharge", 0.0)),
            peak_season_surcharge=surcharges.get("pss", data.get("peak_season_surcharge", 0.0)),
            congestion_surcharge=surcharges.get("congestion", data.get("congestion_surcharge", 0.0)),
            war_risk_surcharge=surcharges.get("war_risk", data.get("war_risk_surcharge", 0.0)),
            security_surcharge=surcharges.get("security", data.get("security_surcharge", 0.0)),
            demurrage_income=other.get("demurrage", data.get("demurrage_income", 0.0)),
            detention_income=other.get("detention", data.get("detention_income", 0.0)),
            documentation_fee=other.get("documentation_fee", data.get("documentation_fee", 0.0)),
        )

    def to_dict(self) -> dict:
        return {
            "ocean_freight": self.ocean_freight,
            "thc_origin": self.thc_origin,
            "thc_destination": self.thc_destination,
            "surcharges": {
                "baf": self.bunker_surcharge,
                "caf": self.currency_surcharge,
                "pss": self.peak_season_surcharge,
                "congestion": self.congestion_surcharge,
                "war_risk": self.war_risk_surcharge,
                "security": self.security_surcharge,
            },
            "other": {
                "demurrage": self.demurrage_income,
                "detention": self.detention_income,
                "documentation_fee": self.documentation_fee,
            },
            "total_freight": self.total_freight,
            "total_revenue": self.total_revenue,
        }


class RevenueCalculator:
    """收入计算器"""

    # 标准费率参考
    BASE_FREIGHT_RATES = {
        "ASIA_EUROPE": 1500,      # 亚欧 $/TEU
        "ASIA_USWC": 2000,        # 亚洲-美西
        "ASIA_USEC": 3500,        # 亚洲-美东
        "EUROPE_ASIA": 500,       # 欧亚（回程低价）
        "INTRAREGIONAL": 500,     # 区域内
    }

    @staticmethod
    def calculate_ocean_freight(
        teu: float,
        rate_per_teu: float,
        contract_discount: float = 0.0,
    ) -> float:
        """计算海运运费"""
        if teu <= 0 or rate_per_teu <= 0:
            return 0.0
        discount = max(0.0, min(1.0, contract_discount))
        gross = teu * rate_per_teu
        return gross * (1 - discount)

    @staticmethod
    def calculate_bunker_surcharge(
        teu: float,
        base_bunker_price: float,
        current_bunker_price: float,
        surcharge_base_rate: float = 100.0,  # 基础 BAF 费率
    ) -> float:
        """
        计算燃油附加费 (BAF)

        基于燃油价格浮动
        """
        if base_bunker_price <= 0 or current_bunker_price <= 0:
            return 0.0
        ratio = current_bunker_price / base_bunker_price
        return teu * surcharge_base_rate * max(0, ratio - 1.0)

    @staticmethod
    def calculate_peak_season_surcharge(
        teu: float,
        is_peak_season: bool,
        pss_rate: float = 300.0,
    ) -> float:
        """计算旺季附加费"""
        return teu * pss_rate if is_peak_season else 0.0

    @staticmethod
    def calculate_port_congestion_surcharge(
        teu: float,
        congestion_factor: float,
        base_rate: float = 100.0,
    ) -> float:
        """计算港口拥堵附加费"""
        if congestion_factor <= 1.0 or base_rate <= 0:
            return 0.0
        extra = (congestion_factor - 1.0) * base_rate
        return teu * extra

    @staticmethod
    def calculate_voyage_revenue(
        bookings: list,  # list[Booking]
        is_peak_season: bool = False,
        current_bunker_price: float = 600.0,
        base_bunker_price: float = 400.0,
        thc_rate_per_teu: float = 200.0,
    ) -> RevenueBreakdown:
        """计算整船航次总收入"""
        revenue = RevenueBreakdown()

        for booking in bookings:
            teu = booking.cargo.teu_required
            rate = booking.cargo.freight_rate_per_teu

            # 运费
            revenue.ocean_freight += RevenueCalculator.calculate_ocean_freight(
                teu, rate, contract_discount=0.0
            )
            # THC
            revenue.thc_origin += teu * thc_rate_per_teu
            revenue.thc_destination += teu * thc_rate_per_teu
            # BAF
            revenue.bunker_surcharge += RevenueCalculator.calculate_bunker_surcharge(
                teu, base_bunker_price, current_bunker_price
            )
            # PSS
            revenue.peak_season_surcharge += RevenueCalculator.calculate_peak_season_surcharge(
                teu, is_peak_season
            )

        return revenue

    @staticmethod
    def calculate_profit(
        revenue: RevenueBreakdown,
        cost_breakdown: "CostBreakdown",
    ) -> dict:
        """计算利润"""
        total_revenue = revenue.total_revenue
        total_cost = cost_breakdown.total_cost
        profit = total_revenue - total_cost
        margin = (profit / total_revenue * 100) if total_revenue > 0 else 0.0

        return {
            "revenue": total_revenue,
            "cost": total_cost,
            "profit": profit,
            "margin_percent": round(margin, 2),
        }
