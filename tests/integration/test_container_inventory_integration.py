"""
集成测试：ContainerInventory + Cargo + Slot 的空箱调配与装货
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

import pytest
from liner_odyssey.domain.container import Container, ContainerInventory, ContainerType, ContainerStatus


class TestContainerInventoryIntegration:
    """Container + ContainerInventory 集成测试"""

    def test_empty_container_pickup_and_return(self):
        """场景 8: 提取空箱 -> 装载货物 -> 归还空箱的完整流程"""
        # 1. 建立库存
        inv = ContainerInventory(
            port_code="SHA",
            empty_count_20=100,
            empty_count_40=50,
            loaded_count_20=0,
            loaded_count_40=0,
        )

        # 2. 检查空箱可用性
        assert inv.has_empty(1, count=10) is True  # 10 个 20' 箱
        assert inv.has_empty(2, count=30) is True  # 30 个 40' 箱
        assert inv.has_empty(2, count=60) is False  # 超过了 50 个 40' 的限制

        # 3. 提取 20' 空箱
        assert inv.take_empty(1, count=10) is True
        assert inv.empty_count_20 == 90

        # 4. 提取 40' 空箱
        assert inv.take_empty(2, count=20) is True
        assert inv.empty_count_40 == 30

        # 5. 创建箱子并装货
        c20 = Container(id="MSCU100001", container_type=ContainerType.DRY_20,
                        status=ContainerStatus.EMPTY,
                        tare_weight_kg=2200, max_gross_weight_kg=30480)
        assert c20.load_cargo(15000) is True
        assert c20.payload_kg == 15000

        c40 = Container(id="MSCU200001", container_type=ContainerType.DRY_40,
                        status=ContainerStatus.EMPTY,
                        tare_weight_kg=3800, max_gross_weight_kg=34000)
        assert c40.load_cargo(25000) is True
        assert c40.payload_kg == 25000

        # 6. 装载后更新库存
        inv.loaded_count_20 += 10
        inv.loaded_count_40 += 20
        assert inv.total_teu == 90 + (30 * 2) + 10 + (20 * 2)

        # 7. 归还空箱
        inv.return_empty(1, count=5)
        assert inv.empty_count_20 == 95

    def test_has_empty_mixed_teu_requirements(self):
        """场景 9: has_empty 支持混合 TEU 需求"""
        inv = ContainerInventory(
            port_code="SHA",
            empty_count_20=10,
            empty_count_40=5,
        )

        # 需要 3 TEU: 1x40' + 1x20' = 2+1 = 3
        assert inv.has_empty(3, count=1) is True

        # 需要 6 TEU: 需要 3x40' ，但只有 5 个 40'
        assert inv.has_empty(6, count=1) is True  # 3x40' = 6, 库存有 5 个 40' ≥ 3

        # 需要 12 TEU: 需要 6x40' ，但只有 5 个
        assert inv.has_empty(12, count=1) is False  # 需要 6 个 40' 但只有 5

        # 需要 11 TEU: 5x40' + 1x20' = 10+1 = 11，有 5 个 40' + 10 个 20'
        assert inv.has_empty(11, count=1) is True
