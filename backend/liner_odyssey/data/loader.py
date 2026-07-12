"""数据加载器 - 统一的数据加载接口"""

from copy import deepcopy
from typing import Optional

from ..config import settings
from ..config.data_paths import DataPaths
from .ais_file import AISOverlayReport, apply_ais_csv
from .ports import load_default_ports, load_default_ports_dict
from .vessels import load_default_vessels, load_default_vessels_dict
from .routes import load_default_routes, load_default_routes_dict
from .trade_lanes import load_default_trade_lanes, load_default_trade_lanes_dict

from ..domain.port import Port
from ..domain.vessel import Vessel
from ..domain.route import Route
from ..domain.cargo import CargoType


class DataLoader:
    """统一数据加载器，提供仿真所需的所有数据"""

    def __init__(self):
        self._ports: dict[str, Port] = {}
        self._vessels: dict[str, Vessel] = {}
        self._ais_vessels: dict[str, Vessel] = {}
        self._routes: dict[str, Route] = {}
        self._ais_overlay: AISOverlayReport | None = None

    def load_default(self):
        """加载所有默认数据集"""
        self._ports = load_default_ports_dict()
        self._vessels = load_default_vessels_dict()
        self._routes = load_default_routes_dict()
        paths = DataPaths(settings.DATA_DIR)
        self._ais_vessels = deepcopy(self._vessels)
        self._ais_overlay = apply_ais_csv(self._ais_vessels, paths.raw / DataPaths.AIS_DATA)

    @property
    def ports(self) -> dict[str, Port]:
        return self._ports

    @property
    def vessels(self) -> dict[str, Vessel]:
        return self._vessels

    @property
    def ais_vessels(self) -> dict[str, Vessel]:
        return self._ais_vessels

    @property
    def routes(self) -> dict[str, Route]:
        return self._routes

    @property
    def ais_overlay(self) -> AISOverlayReport | None:
        return self._ais_overlay

    def get_port(self, code: str) -> Optional[Port]:
        return self._ports.get(code)

    def get_vessel(self, imo: str) -> Optional[Vessel]:
        return self._vessels.get(imo)

    def get_route(self, route_id: str) -> Optional[Route]:
        return self._routes.get(route_id)

    def get_vessels_by_operator(self, operator: str) -> list[Vessel]:
        return [v for v in self._vessels.values() if getattr(v, "operator", None) == operator]

    def get_routes_by_region(self, region: str) -> list[Route]:
        return [
            route
            for route in self._routes.values()
            if any(
                self._ports[port_code].region.value == region
                for port_code in route.rotation
                if port_code in self._ports
            )
        ]

    def generate_cargo_demand(
        self,
        origin_code: str,
        destination_code: str,
        cargo_type: CargoType = CargoType.GENERAL,
        quantity_teu: float = 100.0,
    ) -> dict:
        """生成模拟货物需求"""
        origin = self.get_port(origin_code)
        destination = self.get_port(destination_code)

        if not origin or not destination:
            raise ValueError(f"港口代码无效: {origin_code} -> {destination_code}")

        return {
            "origin": origin_code,
            "destination": destination_code,
            "cargo_type": cargo_type,
            "quantity_teu": quantity_teu,
        }
