from pathlib import Path


class DataPaths:
    """数据文件路径统一管理"""

    def __init__(self, data_dir: Path):
        self.raw = data_dir / "raw"
        self.processed = data_dir / "processed"
        self.fixtures = data_dir / "fixtures"

    # 原始数据
    PORTS_CSV: str = "world_ports.csv"
    ROUTES_CSV: str = "shipping_routes.csv"
    VESSELS_CSV: str = "world_fleet.csv"
    TRADE_LANES_CSV: str = "trade_lanes.csv"
    AIS_DATA: str = "ais_sample.csv"
    WORLD_PORT_INDEX_JSON: str = "world_port_index.json"

    # 处理后数据
    PORT_GEOJSON: str = "ports.geojson"
    ROUTE_NETWORK: str = "route_network.json"
    PORT_COORDINATE_CACHE: str = "port_coordinates_wpi.json"
