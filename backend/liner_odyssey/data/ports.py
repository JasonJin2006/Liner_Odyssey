"""全球港口数据集 - 基于2024年真实数据

数据来源：
- 港口吞吐量排名: World Shipping Council / Lloyd's List 2024
- 泊位信息: 各港务局官方数据 / 行业报告
- 费率和效率参数: Drewry / 行业经验估算
- 地理坐标: 全球港口数据库 / 海事公开数据

注：数据按区域拆分到 ports_data/ 目录的各文件中，由本模块统一加载。
"""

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
    return ports


def load_default_ports_dict() -> dict[str, Port]:
    """按端口代码索引的字典"""
    return {p.code: p for p in load_default_ports()}
