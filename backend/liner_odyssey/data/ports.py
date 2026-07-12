"""全球港口数据集 - 基于2024年真实数据

数据来源：
- 港口吞吐量排名: World Shipping Council / Lloyd's List 2024
- 泊位信息: 各港务局官方数据 / 行业报告
- 费率和效率参数: Drewry / 行业经验估算
- 地理坐标: 全球港口数据库 / 海事公开数据

注：数据按区域拆分到 ports_data/ 目录的各文件中，由本模块统一加载。
"""

import json
from dataclasses import replace

from ..config import settings
from ..config.data_paths import DataPaths
from ..domain.port import Port

try:
    from .ports_data.asia_north import load_ports as load_asia_north
except ImportError:
    load_asia_north = lambda: []
try:
    from .ports_data.asia_southeast import load_ports as load_asia_southeast
except ImportError:
    load_asia_southeast = lambda: []
try:
    from .ports_data.middle_east import load_ports as load_middle_east
except ImportError:
    load_middle_east = lambda: []
try:
    from .ports_data.europe_north import load_ports as load_europe_north
except ImportError:
    load_europe_north = lambda: []
try:
    from .ports_data.europe_med import load_ports as load_europe_med
except ImportError:
    load_europe_med = lambda: []
try:
    from .ports_data.north_america_west import load_ports as load_na_west
except ImportError:
    load_na_west = lambda: []
try:
    from .ports_data.north_america_east import load_ports as load_na_east
except ImportError:
    load_na_east = lambda: []
try:
    from .ports_data.south_america import load_ports as load_south_america
except ImportError:
    load_south_america = lambda: []
try:
    from .ports_data.africa import load_ports as load_africa
except ImportError:
    load_africa = lambda: []

TERMINAL_DISPLAY_COORDINATES: dict[str, tuple[float, float]] = {
    # Coordinates are tuned to the operating harbor or container terminal
    # instead of the nearby city centroid. They are used for map display and
    # route anchoring until the raw World Port Index/UN LOCODE import is active.
    "AEJEA": (25.0120, 55.0610),
    "ARBUE": (-34.5800, -58.3700),
    "BEANR": (51.3000, 4.2800),
    "BRSSZ": (-23.9500, -46.3200),
    "CABCT": (49.2900, -123.1100),
    "CIVRI": (5.2900, -4.0000),
    "CLSAI": (-33.5900, -71.6200),
    "CNGZQ": (22.7300, 113.6200),
    "CNNGB": (29.8900, 121.8700),
    "CNQDG": (36.0300, 120.2000),
    "CNSHA": (30.6260, 122.0600),
    "CNSNZ": (22.5500, 114.2700),
    "CNTNG": (38.9900, 117.7500),
    "DEHAM": (53.5400, 9.9400),
    "EGALY": (31.2000, 29.8800),
    "ESBCN": (41.3500, 2.1600),
    "FRLEH": (49.4800, 0.1500),
    "GBLON": (51.5100, 0.4900),
    "GRPIR": (37.9400, 23.6300),
    "HKHKG": (22.3300, 114.1200),
    "IDJKT": (-6.1000, 106.8800),
    "ITGOA": (44.4100, 8.9100),
    "JPTYO": (35.6100, 139.7900),
    "JPYOK": (35.4300, 139.6700),
    "KRPUS": (35.0800, 128.8200),
    "MGTNR": (-18.1500, 49.4200),
    "MYPKG": (2.9500, 101.3000),
    "MYTPP": (1.3600, 103.5500),
    "NGLOS": (6.4400, 3.3600),
    "NLRTM": (51.9500, 4.1300),
    "OMSLD": (16.9500, 54.0100),
    "PEBUE": (-12.0500, -77.1500),
    "SAAWB": (22.3900, 39.0900),
    "SAJED": (21.4700, 39.1700),
    "SGSIN": (1.2800, 103.7500),
    "TRISK": (40.9700, 28.6800),
    "USCHS": (32.8300, -79.9100),
    "USLAX": (33.7300, -118.2600),
    "USLGB": (33.7500, -118.2000),
    "USNOR": (36.9300, -76.3300),
    "USNYC": (40.6800, -74.1500),
    "USSAV": (32.1300, -81.1500),
    "USSEA": (47.5800, -122.3400),
    "VNHPH": (20.8600, 106.7800),
    "ZADUR": (-29.8800, 31.0400),
}


def _load_coordinate_cache() -> dict[str, dict]:
    path = DataPaths(settings.DATA_DIR).processed / DataPaths.PORT_COORDINATE_CACHE
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    ports = payload.get("ports")
    return ports if isinstance(ports, dict) else {}


def _with_display_coordinates(port: Port, coordinate_cache: dict[str, dict]) -> Port:
    cached = coordinate_cache.get(port.code, {})
    coordinates = None
    if cached:
        try:
            coordinates = (float(cached["latitude"]), float(cached["longitude"]))
        except (KeyError, TypeError, ValueError):
            coordinates = None

    if coordinates is None:
        coordinates = TERMINAL_DISPLAY_COORDINATES.get(port.code)

    if not coordinates:
        return port
    latitude, longitude = coordinates
    return replace(port, latitude=latitude, longitude=longitude)


def load_default_ports() -> list[Port]:
    """加载所有区域港口数据"""
    ports = []
    ports.extend(load_asia_north())
    ports.extend(load_asia_southeast())
    ports.extend(load_middle_east())
    ports.extend(load_europe_north())
    ports.extend(load_europe_med())
    ports.extend(load_na_west())
    ports.extend(load_na_east())
    ports.extend(load_south_america())
    ports.extend(load_africa())
    coordinate_cache = _load_coordinate_cache()
    return [_with_display_coordinates(port, coordinate_cache) for port in ports]


def load_default_ports_dict() -> dict[str, Port]:
    """按端口代码索引的字典"""
    return {p.code: p for p in load_default_ports()}
