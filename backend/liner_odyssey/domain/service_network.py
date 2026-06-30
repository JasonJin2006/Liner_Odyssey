"""航线网络领域模型"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ServiceNetwork:
    """
    航线网络

    管理所有航线之间的连接关系，支持中转路径查询和分析。
    """
    routes: dict[str, "Route"] = field(default_factory=dict)  # noqa: F821
    ports: dict[str, "Port"] = field(default_factory=dict)    # noqa: F821

    @classmethod
    def from_dict(cls, data: dict) -> "ServiceNetwork":
        from .route import Route as _Route
        from .port import Port as _Port
        routes = {}
        for rdata in data.get("routes", []):
            route = _Route.from_dict(rdata)
            routes[route.id] = route
        ports = {}
        for pdata in data.get("ports", []):
            port = _Port.from_dict(pdata)
            ports[port.code] = port
        return cls(routes=routes, ports=ports)

    def add_route(self, route):
        """添加航线"""
        self.routes[route.id] = route
        for port_code in route.rotation:
            if port_code in self.ports:
                if route.id not in self.ports[port_code].connected_routes:
                    self.ports[port_code].connected_routes.append(route.id)

    def add_port(self, port):
        """添加港口"""
        self.ports[port.code] = port

    def find_connections(self, port_code: str) -> list[dict]:
        """
        查找从某个港口出发的所有直达连接

        Returns:
            [{"route_id", "route_name", "destination",
              "distance_nm", "transit_time_hours"}, ...]
        """
        connections = []
        for route in self.routes.values():
            rotation = route.rotation
            if port_code in rotation:
                idx = rotation.index(port_code)
                if idx + 1 < len(rotation):
                    leg = next(
                        (l for l in route.legs
                         if l.origin_port == port_code),
                        None,
                    )
                    connections.append({
                        "route_id": route.id,
                        "route_name": route.name,
                        "destination": rotation[idx + 1],
                        "distance_nm": leg.distance_nm if leg else 0.0,
                        "transit_time_hours": leg.transit_time_hours if leg else 0.0,
                    })
        return connections

    def find_path(self, origin: str, destination: str,
                  max_transfers: int = 2, max_paths: int = 10) -> list[list[str]]:
        """
        寻找两个港口间的可行路径

        使用 BFS 搜索，支持多段中转

        Args:
            origin: 起运港代码
            destination: 目的港代码
            max_transfers: 最大中转次数
            max_paths: 最大返回路径数
        """
        from collections import deque

        if origin == destination:
            return [[origin]]

        paths = []
        queue = deque([(origin, [origin])])

        while queue and len(paths) < max_paths:
            current, path = queue.popleft()
            if len(path) - 1 > max_transfers:
                continue

            for conn in self.find_connections(current):
                next_port = conn["destination"]
                # 避免路径中重复经过同一港口
                if next_port in path:
                    continue
                if next_port == destination:
                    paths.append(path + [next_port])
                    continue
                if len(path) - 1 < max_transfers:
                    queue.append((next_port, path + [next_port]))

        return paths

    def to_dict(self) -> dict:
        return {
            "routes_count": len(self.routes),
            "ports_count": len(self.ports),
            "routes": [r.to_dict() for r in self.routes.values()],
            "ports": [p.to_dict() for p in self.ports.values()],
        }
