"""ServiceNetwork 领域模型单元测试"""

import pytest
from liner_odyssey.domain import ServiceNetwork, Route, RouteType, Leg
from liner_odyssey.domain import Port


def _make_route(route_id: str, name: str, rotation: list[str]) -> Route:
    route = Route(id=route_id, name=name, route_type=RouteType.MAINLINE)
    route.rotation = rotation
    for i in range(len(rotation) - 1):
        route.add_leg(rotation[i], rotation[i + 1], distance_nm=1000.0)
    return route


def _make_port(code: str, name: str) -> Port:
    return Port(code=code, name=name, latitude=0.0, longitude=0.0)


class TestServiceNetworkConstruction:
    """ServiceNetwork 构造测试"""

    def test_empty_network(self):
        net = ServiceNetwork()
        assert net.routes == {}
        assert net.ports == {}

    def test_add_route(self):
        net = ServiceNetwork()
        route = _make_route("AE1", "Asia-Europe 1", ["CNSHA", "SGSIN", "NLRTM"])
        net.add_route(route)
        assert "AE1" in net.routes
        assert net.routes["AE1"] is route

    def test_add_port(self):
        net = ServiceNetwork()
        port = _make_port("CNSHA", "Shanghai")
        net.add_port(port)
        assert "CNSHA" in net.ports

    def test_add_route_updates_port_connections(self):
        net = ServiceNetwork()
        port_cnsha = _make_port("CNSHA", "Shanghai")
        port_sgsin = _make_port("SGSIN", "Singapore")
        net.add_port(port_cnsha)
        net.add_port(port_sgsin)
        route = _make_route("AE1", "Asia-Europe 1", ["CNSHA", "SGSIN", "NLRTM"])
        net.add_route(route)
        assert "AE1" in port_cnsha.connected_routes
        assert "AE1" in port_sgsin.connected_routes

    def test_add_route_no_duplicate_connections(self):
        net = ServiceNetwork()
        port = _make_port("CNSHA", "Shanghai")
        net.add_port(port)
        route = _make_route("AE1", "Asia-Europe 1", ["CNSHA", "SGSIN"])
        net.add_route(route)
        net.add_route(route)  # add again
        assert port.connected_routes.count("AE1") == 1

    def test_add_route_no_port_added(self):
        """端口未添加到 network 时不报错"""
        net = ServiceNetwork()
        route = _make_route("AE1", "Asia-Europe 1", ["CNSHA", "SGSIN"])
        net.add_route(route)
        assert "AE1" in net.routes


class TestServiceNetworkFindConnections:
    """ServiceNetwork.find_connections 测试"""

    @pytest.fixture
    def network(self):
        net = ServiceNetwork()
        for code, name in [("CNSHA", "Shanghai"), ("SGSIN", "Singapore"),
                           ("NLRTM", "Rotterdam"), ("LKCOL", "Colombo")]:
            net.add_port(_make_port(code, name))
        net.add_route(_make_route("AE1", "Asia-Europe 1",
                                   ["CNSHA", "SGSIN", "NLRTM"]))
        net.add_route(_make_route("CI1", "China-India 1",
                                   ["CNSHA", "LKCOL", "SGSIN"]))
        return net

    def test_find_connections_first_port(self, network):
        conns = network.find_connections("CNSHA")
        assert len(conns) == 2  # AE1 -> SGSIN, CI1 -> LKCOL

    def test_find_connections_mid_port(self, network):
        conns = network.find_connections("SGSIN")
        # AE1: SGSIN -> NLRTM; CI1: SGSIN 是最后一个港口, 没有后续连接
        assert len(conns) == 1
        assert conns[0]["destination"] == "NLRTM"

    def test_find_connections_last_port(self, network):
        conns = network.find_connections("NLRTM")
        assert len(conns) == 0

    def test_find_connections_unknown_port(self, network):
        conns = network.find_connections("XXX")
        assert len(conns) == 0

    def test_connection_has_distance_and_transit_time(self, network):
        conns = network.find_connections("CNSHA")
        for c in conns:
            assert "distance_nm" in c
            assert "transit_time_hours" in c
            assert c["distance_nm"] > 0
            assert c["transit_time_hours"] > 0

    def test_connection_keys(self, network):
        conns = network.find_connections("CNSHA")
        for c in conns:
            expected_keys = {"route_id", "route_name", "destination",
                             "distance_nm", "transit_time_hours"}
            assert set(c.keys()) == expected_keys


class TestServiceNetworkFindPath:
    """ServiceNetwork.find_path 测试"""

    @pytest.fixture
    def network(self):
        net = ServiceNetwork()
        for code, name in [("CNSHA", "Shanghai"), ("SGSIN", "Singapore"),
                           ("NLRTM", "Rotterdam"), ("LKCOL", "Colombo"),
                           ("DEHAM", "Hamburg"), ("AEJEA", "Jebel Ali")]:
            net.add_port(_make_port(code, name))
        net.add_route(_make_route("AE1", "Asia-Europe 1",
                                   ["CNSHA", "SGSIN", "NLRTM", "DEHAM"]))
        net.add_route(_make_route("CI1", "China-India 1",
                                   ["CNSHA", "LKCOL", "SGSIN"]))
        net.add_route(_make_route("ME1", "Mideast 1",
                                   ["SGSIN", "AEJEA", "LKCOL"]))
        return net

    def test_path_origin_equals_destination(self, network):
        paths = network.find_path("CNSHA", "CNSHA")
        assert paths == [["CNSHA"]]

    def test_path_direct(self, network):
        paths = network.find_path("CNSHA", "SGSIN", max_transfers=0)
        assert len(paths) >= 1
        assert ["CNSHA", "SGSIN"] in paths

    def test_path_one_transfer(self, network):
        paths = network.find_path("CNSHA", "NLRTM", max_transfers=1)
        assert len(paths) >= 1
        # direct via AE1
        assert ["CNSHA", "SGSIN", "NLRTM"] in paths

    def test_path_two_transfers(self, network):
        paths = network.find_path("CNSHA", "DEHAM", max_transfers=2)
        assert len(paths) >= 1
        assert ["CNSHA", "SGSIN", "NLRTM", "DEHAM"] in paths

    def test_path_no_possible_path(self, network):
        paths = network.find_path("CNSHA", "XXX", max_transfers=2)
        assert paths == []

    def test_path_multiple_paths(self, network):
        paths = network.find_path("CNSHA", "SGSIN", max_transfers=2)
        # direct via AE1, CI1->SGSIN, or CNSHA->LKCOL->SGSIN via CI1->ME1
        assert len(paths) >= 2

    def test_path_max_paths_limit(self, network):
        paths = network.find_path("CNSHA", "DEHAM", max_transfers=5)
        assert len(paths) <= 10  # 内部 max_paths = 10

    def test_path_no_duplicate_ports(self, network):
        paths = network.find_path("CNSHA", "SGSIN", max_transfers=2)
        for path in paths:
            assert len(path) == len(set(path)), f"路径 {path} 包含重复港口"

    def test_path_respects_max_transfers(self, network):
        paths = network.find_path("CNSHA", "DEHAM", max_transfers=0)
        # 0 transfers: 只能直达, CNSHA到DEHAM 没有直接连接
        assert paths == []


class TestServiceNetworkToDict:
    """ServiceNetwork.to_dict 测试"""

    def test_to_dict_empty(self):
        net = ServiceNetwork()
        d = net.to_dict()
        assert d["routes_count"] == 0
        assert d["ports_count"] == 0
        assert d["routes"] == []
        assert d["ports"] == []

    def test_to_dict_with_data(self):
        net = ServiceNetwork()
        port = _make_port("CNSHA", "Shanghai")
        route = _make_route("AE1", "Asia-Europe 1", ["CNSHA", "SGSIN"])
        net.add_port(port)
        net.add_route(route)
        d = net.to_dict()
        assert d["routes_count"] == 1
        assert d["ports_count"] == 1
        assert d["routes"][0]["id"] == "AE1"
        assert d["ports"][0]["code"] == "CNSHA"

    def test_to_dict_all_keys_present(self):
        net = ServiceNetwork()
        d = net.to_dict()
        expected_keys = {"routes_count", "ports_count", "routes", "ports"}
        assert set(d.keys()) == expected_keys
