"""成本计算领域模型"""

from dataclasses import dataclass, field
from typing import Optional, Callable


@dataclass
class CostBreakdown:
    """成本明细"""
    # 航次变动成本
    bunker_cost: float = 0.0          # 燃油费
    port_charges: float = 0.0         # 港口使费
    canal_dues: float = 0.0           # 运河费
    cargo_handling: float = 0.0       # 装卸费
    container_lease: float = 0.0      # 集装箱租赁费

    # 航次固定成本
    vessel_operating: float = 0.0     # 船舶运营费（含船员工资、保险等）
    charter_hire: float = 0.0         # 租金（如为租入船）
    maintenance: float = 0.0          # 维护费

    # 管理/其他
    administrative: float = 0.0       # 管理费
    insurance: float = 0.0            # 保险费
    overhead: float = 0.0             # 其他间接费用

    @property
    def total_voyage_cost(self) -> float:
        """航次总成本"""
        return (self.bunker_cost + self.port_charges + self.canal_dues +
                self.cargo_handling + self.container_lease)

    @property
    def total_fixed_cost(self) -> float:
        """固定成本"""
        return self.vessel_operating + self.charter_hire + self.maintenance

    @property
    def total_cost(self) -> float:
        """总成本"""
        return self.total_voyage_cost + self.total_fixed_cost + \
            self.administrative + self.insurance + self.overhead

    @classmethod
    def from_dict(cls, data: dict) -> "CostBreakdown":
        return cls(
            bunker_cost=data.get("bunker", 0.0),
            port_charges=data.get("port_charges", 0.0),
            canal_dues=data.get("canal_dues", 0.0),
            cargo_handling=data.get("cargo_handling", 0.0),
            container_lease=data.get("container_lease", 0.0),
            vessel_operating=data.get("vessel_operating", 0.0),
            charter_hire=data.get("charter_hire", 0.0),
            maintenance=data.get("maintenance", 0.0),
            administrative=data.get("administrative", 0.0),
            insurance=data.get("insurance", 0.0),
            overhead=data.get("overhead", 0.0),
        )

    def cost_per_teu(self, teu_count: float) -> float:
        """单 TEU 成本"""
        if teu_count <= 0:
            return 0.0
        return self.total_cost / teu_count

    def to_dict(self) -> dict:
        return {
            "bunker": self.bunker_cost,
            "port_charges": self.port_charges,
            "canal_dues": self.canal_dues,
            "cargo_handling": self.cargo_handling,
            "container_lease": self.container_lease,
            "vessel_operating": self.vessel_operating,
            "charter_hire": self.charter_hire,
            "maintenance": self.maintenance,
            "administrative": self.administrative,
            "insurance": self.insurance,
            "overhead": self.overhead,
            "total_voyage_cost": self.total_voyage_cost,
            "total_fixed_cost": self.total_fixed_cost,
            "total_cost": self.total_cost,
        }


class CostCalculator:
    """成本计算器

    当前为静态方法集合。如需要策略注入（不同船型不同费率），
    可重构为普通方法并子类化覆盖费率。
    """

    # 默认费率（$/天），可通过参数覆盖
    DEFAULT_OPERATING_RATE = 5000.0
    DEFAULT_INSURANCE_RATE = 2000.0
    DEFAULT_OVERHEAD_RATE = 1000.0

    @staticmethod
    def calculate_voyage_bunker_cost(
        distance_nm: float,
        speed_knots: float,
        consumption_func,
        fuel_price_per_ton: float,
        sea_days_buffer: float = 0.1,    # 10% 航程缓冲
    ) -> float:
        """
        计算航次燃油成本

        Args:
            distance_nm: 航行距离（海里）
            speed_knots: 平均航速（节）
            consumption_func: 油耗函数 (speed) -> tons/day
            fuel_price_per_ton: 燃油单价
            sea_days_buffer: 裕度比例

        Returns:
            燃油总成本（$）
        """
        if speed_knots <= 0 or distance_nm <= 0:
            return 0.0
        sea_hours = distance_nm / speed_knots
        sea_days = sea_hours / 24 * (1 + sea_days_buffer)
        daily_consumption = consumption_func(speed_knots)
        if daily_consumption <= 0:
            return 0.0
        total_tons = daily_consumption * sea_days
        return total_tons * fuel_price_per_ton

    @staticmethod
    def calculate_port_charges(
        moves: int,
        port_charge_per_move: float,
        hours_at_berth: float,
        berth_charge_per_hour: float,
        pilotage: float = 0.0,
        towage: float = 0.0,
    ) -> float:
        """计算港口费用"""
        if moves < 0 or hours_at_berth < 0:
            return 0.0
        stevedore = moves * port_charge_per_move
        berth = hours_at_berth * berth_charge_per_hour
        return stevedore + berth + pilotage + towage

    @staticmethod
    def calculate_charter_cost(
        daily_rate: float,
        days: float,
    ) -> float:
        """计算租船成本"""
        return daily_rate * days

    @staticmethod
    def calculate_voyage_cost_breakdown(
        voyage_days: float,
        distance_nm: float,
        speed_knots: float,
        moves_count: int,
        port_hours: float,
        fuel_price: float,
        charter_rate: float,
        consumption_func,
        port_charge_per_move: float = 150.0,
        berth_charge_per_hour: float = 500.0,
        daily_operating_rate: Optional[float] = None,
        daily_insurance_rate: Optional[float] = None,
        daily_overhead_rate: Optional[float] = None,
    ) -> CostBreakdown:
        """计算完整航次成本"""
        bunker = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm, speed_knots, consumption_func, fuel_price
        )
        port = CostCalculator.calculate_port_charges(
            moves_count, port_charge_per_move, port_hours, berth_charge_per_hour
        )
        charter = CostCalculator.calculate_charter_cost(charter_rate, voyage_days)

        op_rate = daily_operating_rate if daily_operating_rate is not None else CostCalculator.DEFAULT_OPERATING_RATE
        ins_rate = daily_insurance_rate if daily_insurance_rate is not None else CostCalculator.DEFAULT_INSURANCE_RATE
        ovh_rate = daily_overhead_rate if daily_overhead_rate is not None else CostCalculator.DEFAULT_OVERHEAD_RATE

        return CostBreakdown(
            bunker_cost=bunker,
            port_charges=port,
            charter_hire=charter,
            vessel_operating=voyage_days * op_rate,
            insurance=voyage_days * ins_rate,
            overhead=voyage_days * ovh_rate,
        )
