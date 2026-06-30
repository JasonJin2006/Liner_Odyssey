"""
集成测试：ServiceNetwork + Route 的多路径规划
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

import pytest
from liner_odyssey.domain.route import Route, RouteType, Leg
from liner_odyssey.domain.port import Port, Berth, BerthType, PortRegion
from liner_odyssey.domain.service_network import ServiceNetwork


class TestServiceNetworkRouting:
    """ServiceNetwork 网络路由集成测试"""

    @pytest.fixture
    def setup_three_line_network(self):
        """搭建 3 条航线的测试网络"""
        net = ServiceNetwork()

        # 港口
        ports = {
            "SHA": Port(code="SHA", name="Shanghai", region=PortRegion.ASIA_NORTH, country="CN",
                        latitude=31.23, longitude=121.47, max_draft_m=15),
            "SIN": Port(code="SIN", name="Singapore", region=PortRegion.ASIA_SOUTHEAST, country="SG",
                        latitude=1.28, longitude=103.85, max_draft_m=16),
            "HAM": Port(code="HAM", name="Hamburg", region=PortRegion.EUROPE_NORTH, country="DE",
                        latitude=53.55, longitude=9.99, max_draft_m=15),
            "ROT": Port(code="ROT", name="Rotterdam", region=PortRegion.EUROPE_NORTH, country="NL",
                        latitude=51.92, longitude=4.48, max_draft_m=16),
            "LGB": Port(code="LGB", name="Long Beach", region=PortRegion.NORTH_AMERICA_WEST, country="US",
                        latitude=33.75, longitude=-118.19, max_draft_m=16),
            "BUS": Port(code="BUS", name="Busan", region=PortRegion.ASIA_NORTH, country="KR",
                        latitude=35.10, longitude=129.03, max_draft_m=15),
        }
        for p in ports.values():
            net.add_port(p)

        # 航线 1: 亚洲-欧洲（SHA->SIN->HAM）
        r1 = Route(id="AE1", name="Asia-Europe 1", route_type=RouteType.MAINLINE,
                   rotation=["SHA", "SIN", "HAM"])
        r1.add_leg("SHA", "SIN", 2200, speed_knots=20)
        r1.add_leg("SIN", "HAM", 5700, speed_knots=20)
        net.add_route(r1)

        # 航线 2: 亚洲-北美（SHA->BUS->LGB）
        r2 = Route(id="TP1", name="Trans-Pacific 1", route_type=RouteType.MAINLINE,
                   rotation=["SHA", "BUS", "LGB"])
        r2.add_leg("SHA", "BUS", 500, speed_knots=20)
        r2.add_leg("BUS", "LGB", 4700, speed_knots=20)
        net.add_route(r2)

        # 航线 3: 欧洲区域内（ROT->HAM）feeder
        r3 = Route(id="FE1", name="Europe Feeder 1", route_type=RouteType.FEEDER,
                   rotation=["ROT", "HAM"])
        r3.add_leg("ROT", "HAM", 300, speed_knots=16)
        net.add_route(r3)

        return net, ports

    def test_direct_connection(self, setup_three_line_network):
        """场景 10: 直达连接查询"""
        net, ports = setup_three_line_network

        # SHA->SIN 在 AE1 航线上直达
        conns = net.find_connections("SHA")
        dests = [c["destination"] for c in conns]
        assert "SIN" in dests
        assert "BUS" in dests  # SHA->BUS 也在 TP1 上直达

        # 验证有距离和时间信息
        sin_conn = [c for c in conns if c["destination"] == "SIN"][0]
        assert sin_conn.get("distance_nm", 0) > 0
        assert sin_conn.get("transit_time_hours", 0) > 0

    def test_multi_transfer_path_finding(self, setup_three_line_network):
        """场景 11: 多段中转路径搜索"""
        net, ports = setup_three_line_network

        # SHA->ROT: SHA->SIN(AE1) -> HAM(AE1) -> ROT(FE1)
        # 但 HAM 不在 AE1 的终点 port 方向里
        # SHA->ROT: 不可达，因为 ROT 只连接 HAM，而 HAM 从亚洲不可达至 ROT
        paths = net.find_path("SHA", "ROT", max_transfers=3)
        assert len(paths) == 0  # ROT 未与任何亚洲航线相连

        # SHA->LGB: SHA->BUS(TP1) -> LGB(TP1) = 1 次转港 = 直达
        # 或 SHA->SHA=SIN (AE1) -> 无法到 LGB
        paths2 = net.find_path("SHA", "LGB", max_transfers=2)
        assert len(paths2) > 0
        assert paths2[0] == ["SHA", "BUS", "LGB"]

    def test_path_respects_max_transfers(self, setup_three_line_network):
        """场景 12: 路径搜索尊重最大中转次数"""
        net, ports = setup_three_line_network

        paths = net.find_path("SHA", "LGB", max_transfers=0)
        assert len(paths) == 0  # 0 次中转无法直达

        paths = net.find_path("SHA", "LGB", max_transfers=1)
        assert len(paths) > 0  # 1 次中转（SHA->BUS->LGB）

    def test_path_duplicate_port_prevention(self, setup_three_line_network):
        """场景 13: 路径不含重复港口，BFS 正确性验证"""
        net, ports = setup_three_line_network

        paths = net.find_path("SHA", "BUS", max_transfers=3)
        for path in paths:
            assert len(path) == len(set(path)), f"路径 {path} 包含重复港口"
