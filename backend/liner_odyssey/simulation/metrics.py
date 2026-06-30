"""仿真指标采集器"""

from dataclasses import dataclass, field
from collections import defaultdict
from typing import Optional


@dataclass
class VesselMetrics:
    """船舶运营指标"""
    total_voyages: int = 0
    total_distance_nm: float = 0.0
    total_sea_hours: float = 0.0
    total_port_hours: float = 0.0
    total_fuel_consumed: float = 0.0
    total_cargo_loaded: float = 0.0
    total_cargo_discharged: float = 0.0
    total_delay_hours: float = 0.0
    average_speed_knots: float = 0.0

    @property
    def on_time_performance(self) -> float:
        """准班率"""
        if self.total_voyages == 0:
            return 0.0
        on_time = max(0, self.total_voyages - int(self.total_delay_hours / 24))
        return on_time / self.total_voyages

    def to_dict(self) -> dict:
        return {
            "total_voyages": self.total_voyages,
            "total_distance_nm": round(self.total_distance_nm, 1),
            "total_sea_hours": round(self.total_sea_hours, 1),
            "total_port_hours": round(self.total_port_hours, 1),
            "total_fuel_consumed": round(self.total_fuel_consumed, 1),
            "total_cargo_loaded": round(self.total_cargo_loaded, 1),
            "total_cargo_discharged": round(self.total_cargo_discharged, 1),
            "average_speed": round(self.average_speed_knots, 1),
            "on_time_performance": round(self.on_time_performance * 100, 1),
        }


@dataclass
class PortMetrics:
    """港口运营指标"""
    total_calls: int = 0
    total_teu_handled: float = 0.0
    total_berth_hours: float = 0.0
    average_wait_hours: float = 0.0
    average_berth_productivity: float = 0.0
    congestion_hours: float = 0.0

    @property
    def throughput_teu(self) -> float:
        return self.total_teu_handled

    def to_dict(self) -> dict:
        return {
            "total_calls": self.total_calls,
            "total_teu_handled": round(self.total_teu_handled, 0),
            "average_wait_hours": round(self.average_wait_hours, 1),
            "average_berth_productivity": round(self.average_berth_productivity, 1),
            "congestion_hours": round(self.congestion_hours, 1),
        }


@dataclass
class GlobalMetrics:
    """全局指标"""
    total_vessels: int = 0
    total_ports: int = 0
    total_routes: int = 0
    total_teu_transported: float = 0.0
    total_revenue: float = 0.0
    total_cost: float = 0.0
    total_profit: float = 0.0

    @property
    def profit_margin(self) -> Optional[float]:
        if self.total_revenue <= 0:
            return None
        return (self.total_profit / self.total_revenue) * 100

    @property
    def average_freight_rate_per_teu(self) -> float:
        if self.total_teu_transported <= 0:
            return 0.0
        return self.total_revenue / self.total_teu_transported

    def to_dict(self) -> dict:
        return {
            "total_vessels": self.total_vessels,
            "total_routes": self.total_routes,
            "total_teu_transported": round(self.total_teu_transported, 0),
            "total_revenue": round(self.total_revenue, 2),
            "total_cost": round(self.total_cost, 2),
            "total_profit": round(self.total_profit, 2),
            "profit_margin": round(self.profit_margin, 2) if self.profit_margin else None,
            "avg_freight_rate": round(self.average_freight_rate_per_teu, 2),
        }


class MetricsCollector:
    """指标采集器"""

    def __init__(self):
        self.vessels: dict[str, VesselMetrics] = defaultdict(VesselMetrics)
        self.ports: dict[str, PortMetrics] = defaultdict(PortMetrics)
        self.global_metrics = GlobalMetrics()

    def record_vessel_arrival(self, vessel_imo: str, port_code: str, cargo_teu: float):
        """记录船舶到港"""
        vm = self.vessels[vessel_imo]
        vm.total_cargo_discharged += cargo_teu
        pm = self.ports[port_code]
        pm.total_calls += 1
        pm.total_teu_handled += cargo_teu
        self.global_metrics.total_teu_transported += cargo_teu

    def record_vessel_departure(self, vessel_imo: str, port_code: str, cargo_teu: float):
        """记录船舶离港"""
        vm = self.vessels[vessel_imo]
        vm.total_cargo_loaded += cargo_teu
        pm = self.ports[port_code]
        pm.total_teu_handled += cargo_teu

    def record_voyage_complete(self, vessel_imo: str, distance_nm: float,
                                sea_hours: float, fuel_tons: float):
        """记录航次完成"""
        vm = self.vessels[vessel_imo]
        vm.total_voyages += 1
        vm.total_distance_nm += distance_nm
        vm.total_sea_hours += sea_hours
        vm.total_fuel_consumed += fuel_tons

    def record_cargo_loaded(self, vessel_imo: str, port_code: str, teu: float):
        """记录装货量"""
        vm = self.vessels[vessel_imo]
        vm.total_cargo_loaded += teu
        pm = self.ports[port_code]
        pm.total_teu_handled += teu
        self.global_metrics.total_teu_transported += teu

    def record_cargo_discharged(self, vessel_imo: str, port_code: str, teu: float):
        """记录卸货量"""
        vm = self.vessels[vessel_imo]
        vm.total_cargo_discharged += teu
        pm = self.ports[port_code]
        pm.total_teu_handled += teu
        self.global_metrics.total_teu_transported += teu

    def record_financial(self, revenue: float, cost: float):
        """记录财务数据"""
        self.global_metrics.total_revenue += revenue
        self.global_metrics.total_cost += cost
        self.global_metrics.total_profit += revenue - cost

    def get_all_metrics(self) -> dict:
        """获取全部指标"""
        return {
            "global": self.global_metrics.to_dict(),
            "vessels": {k: v.to_dict() for k, v in self.vessels.items()},
            "ports": {k: v.to_dict() for k, v in self.ports.items()},
        }
