"""空箱调运仿真进程

模拟集装箱库存追踪和空箱调运决策。
"""

import simpy
import logging
import random

from ...domain.container import Container, ContainerType, ContainerStatus
from ..events import EventBus, EventType, SimulationEvent

logger = logging.getLogger(__name__)


# ContainerType 到 TEU 折算系数
CONTAINER_TEU_MULTIPLIER: dict[ContainerType, int] = {
    ContainerType.DRY_20: 1,
    ContainerType.DRY_40: 2,
    ContainerType.HIGH_CUBE_40: 2,
    ContainerType.REEFER_20: 1,
    ContainerType.REEFER_40: 2,
    ContainerType.OPEN_TOP_20: 1,
    ContainerType.FLAT_RACK_20: 1,
    ContainerType.TANK_20: 1,
}


class EmptyContainerInventory:
    """空箱库存管理器"""

    def __init__(self):
        # 各港口的空箱库存: {port_code: {container_type: count}}
        self._inventory: dict[str, dict[ContainerType, int]] = {}
        # 在途空箱: {container_id: Container}
        self._in_transit: dict[str, Container] = {}

    def initialize_port(self, port_code: str, initial_stock: dict[ContainerType, int]):
        """初始化港口的空箱库存"""
        self._inventory[port_code] = dict(initial_stock)

    def add_empty(self, port_code: str, container_type: ContainerType, count: int = 1):
        """空箱入库"""
        if port_code not in self._inventory:
            self._inventory[port_code] = {}
        self._inventory[port_code][container_type] = (
            self._inventory[port_code].get(container_type, 0) + count
        )

    def take_empty(self, port_code: str, container_type: ContainerType, count: int = 1) -> int:
        """提取空箱"""
        if port_code not in self._inventory:
            return 0
        available = self._inventory[port_code].get(container_type, 0)
        actual = min(available, count)
        self._inventory[port_code][container_type] = available - actual
        return actual

    def get_stock(self, port_code: str, container_type: ContainerType) -> int:
        """获取指定港口和类型的空箱库存"""
        return self._inventory.get(port_code, {}).get(container_type, 0)

    def get_port_summary(self, port_code: str) -> dict:
        """获取港口空箱库存摘要"""
        return dict(self._inventory.get(port_code, {}))

    @property
    def total_empty_teu(self) -> int:
        """全局空箱总量（折合 TEU）"""
        total = 0
        for port_inv in self._inventory.values():
            for ctype, count in port_inv.items():
                multiplier = CONTAINER_TEU_MULTIPLIER.get(ctype, 1)
                total += count * multiplier
        return total


def container_repositioning_process(
    env: simpy.Environment,
    event_bus: EventBus,
    inventory: EmptyContainerInventory,
):
    """
    空箱调运仿真进程

    监控各港口空箱库存，当库存失衡时触发调运决策。
    """
    # 各港口理想库存水平 (TEU)
    TARGET_STOCK: dict[str, int] = {
        "CNSHA": 5000, "CNNGB": 3000, "CNSZX": 3000,
        "CNQDG": 2000, "KRPUS": 2500, "JPYOK": 1500,
        "SGSIN": 4000, "MYTPP": 1500, "IDJKT": 1000,
        "NLRTM": 4000, "DEHAM": 2500, "FRLEH": 1500,
        "USLAX": 5000, "USLGB": 3000, "USNYC": 3000,
        "USSAV": 1500, "AEDXB": 3000, "GRPIR": 2000,
        "BRSSZ": 1000, "ZADUR": 500,
    }

    while True:
        yield env.timeout(24 * 7)  # 每周检查一次

        repositioning_decisions = []

        for port_code in list(inventory._inventory.keys()):
            total_stock = sum(
                count * CONTAINER_TEU_MULTIPLIER.get(ct, 1)
                for ct, count in inventory._inventory.get(port_code, {}).items()
            )
            target = TARGET_STOCK.get(port_code, 1000)

            surplus = total_stock - target

            if surplus > 500:
                # 库存过剩，需要调出
                repositioning_decisions.append({
                    "from_port": port_code,
                    "surplus_teu": surplus,
                    "action": "export",
                })
                logger.info(f"[ContainerRepo] {port_code}: 空箱过剩 {surplus:.0f} TEU")
            elif surplus < -300:
                # 库存不足，需要调入
                repositioning_decisions.append({
                    "to_port": port_code,
                    "deficit_teu": -surplus,
                    "action": "import",
                })
                logger.info(f"[ContainerRepo] {port_code}: 空箱短缺 {-surplus:.0f} TEU")

        if repositioning_decisions:
            event_bus.emit_sync(SimulationEvent(
                type=EventType.CONTAINER_REPO,
                timestamp=env.now,
                source="container_repositioning",
                data={
                    "decisions": repositioning_decisions,
                    "total_empty_teu": inventory.total_empty_teu,
                },
            ))

            # 模拟调运：盈余港口 → 短缺港口
            exports = [d for d in repositioning_decisions if d["action"] == "export"]
            imports = [d for d in repositioning_decisions if d["action"] == "import"]
            for export in exports:
                from_port = export["from_port"]
                total_moved = 0
                for ctype in ContainerType:
                    multiplier = CONTAINER_TEU_MULTIPLIER.get(ctype, 1)
                    max_take = int(export["surplus_teu"] / multiplier)
                    available = inventory.get_stock(from_port, ctype)
                    take_count = min(max_take, available)
                    if take_count >= 1:
                        inventory.take_empty(from_port, ctype, take_count)
                        total_moved += take_count * multiplier
                        # 分配到短缺港口（如果有）
                        if imports and total_moved < export["surplus_teu"]:
                            target = imports[0]
                            inventory.add_empty(target["to_port"], ctype, take_count)
