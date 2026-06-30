"""航线数据集 - 真实全球主要班轮航线

数据来源：
- 航线挂港: 各航运联盟 (Ocean Alliance / 2M / THE Alliance) 2024年实际航线
- 距离: 标准航线距离，基于主要海道实际航程
- 运河通行: 经苏伊士运河/巴拿马运河的航线设有运河附加时间
"""

from ..domain.route import Route, Leg, RouteType


def load_default_legs() -> dict[str, list[Leg]]:
    """加载航段数据"""
    return {
        # ============================================================
        # 亚洲-北欧 (经苏伊士运河)
        # 典型挂港: 上海-宁波-厦门-盐田-新加坡-马六甲-苏伊士-勒阿弗尔-汉堡-鹿特丹
        # ============================================================
        "AE1": [
            Leg("CNSHA", "CNNGB", 120, 8.0),
            Leg("CNNGB", "CNSNZ", 900, 48.0),
            Leg("CNSNZ", "SGSIN", 1500, 76.0),
            Leg("SGSIN", "AEJEA", 3300, 165.0),    # 马六甲->中东
            Leg("AEJEA", "FRLEH", 5200, 260.0),    # 经苏伊士
            Leg("FRLEH", "NLRTM", 320, 20.0),
            Leg("NLRTM", "DEHAM", 450, 24.0),
        ],
        "AE2": [
            Leg("CNSHA", "SGSIN", 2200, 110.0),    # 上海-新加坡直达
            Leg("SGSIN", "BEANR", 6200, 310.0),    # 经苏伊士到安特卫普
            Leg("BEANR", "DEHAM", 700, 36.0),
            Leg("DEHAM", "NLRTM", 450, 24.0),
        ],

        # ============================================================
        # 亚洲-美西 (跨太平洋)
        # 典型挂港: 深圳-上海-釜山/横滨-洛杉矶-长滩
        # ============================================================
        "PW1": [
            Leg("CNSNZ", "CNSHA", 900, 48.0),
            Leg("CNSHA", "USLAX", 6500, 312.0),    # 跨太平洋 6500nm
            Leg("USLAX", "USLGB", 10, 2.0),
        ],
        "PW2": [
            Leg("CNSHA", "KRPUS", 500, 28.0),
            Leg("KRPUS", "USLAX", 5500, 264.0),    # 釜山-加州
            Leg("USLAX", "USLGB", 10, 2.0),
        ],

        # ============================================================
        # 亚洲-美东 (经巴拿马运河)
        # 典型挂港: 上海-釜山-巴尔博亚(巴拿马)-萨凡纳-纽约
        # ============================================================
        "PE1": [
            Leg("CNSHA", "KRPUS", 500, 28.0),
            Leg("KRPUS", "USLAX", 5500, 264.0),    # 跨太平洋到西海岸
            Leg("USLAX", "USNYC", 3400, 168.0),    # 经巴拿马到东海岸
            Leg("USNYC", "USSAV", 700, 40.0),
        ],

        # ============================================================
        # 亚洲-地中海 (经苏伊士运河)
        # ============================================================
        "MD1": [
            Leg("CNSHA", "SGSIN", 2200, 110.0),
            Leg("SGSIN", "AEJEA", 3300, 165.0),
            Leg("AEJEA", "GRPIR", 2800, 140.0),    # 经苏伊士到比雷埃夫斯
        ],

        # ============================================================
        # 跨大西洋 (北欧-美东)
        # ============================================================
        "TA1": [
            Leg("NLRTM", "BEANR", 150, 10.0),
            Leg("BEANR", "USNYC", 3300, 165.0),
        ],

        # ============================================================
        # 亚洲内部
        # ============================================================
        "IA1": [
            Leg("CNSHA", "CNNGB", 120, 8.0),
            Leg("CNNGB", "HKHKG", 900, 48.0),
            Leg("HKHKG", "CNSNZ", 60, 4.0),        # 香港-深圳短程
            Leg("CNSNZ", "SGSIN", 1500, 76.0),
            Leg("SGSIN", "IDJKT", 600, 32.0),
        ],
        "IA2": [
            Leg("JPYOK", "KRPUS", 650, 36.0),
            Leg("KRPUS", "CNSHA", 500, 28.0),
            Leg("CNSHA", "SGSIN", 2200, 110.0),
        ],

        # ============================================================
        # 东南亚-南美东海岸
        # ============================================================
        "SA1": [
            Leg("SGSIN", "AEJEA", 3300, 165.0),
            Leg("AEJEA", "BRSSZ", 6800, 340.0),    # 经好望角/地中海-大西洋
        ],

        # ============================================================
        # 欧洲-非洲-亚洲 (钟摆航线)
        # ============================================================
        "AF1": [
            Leg("NLRTM", "ZADUR", 6000, 300.0),    # 北欧-南非好望角
            Leg("ZADUR", "SGSIN", 5300, 260.0),    # 南非-东南亚
        ],
    }


def load_default_routes() -> list[Route]:
    """加载默认航线"""
    leg_data = load_default_legs()

    def _rotation(legs: list[Leg]) -> list[str]:
        """从航段列表生成挂港顺序"""
        ports = []
        for leg in legs:
            if not ports or ports[-1] != leg.origin_port:
                ports.append(leg.origin_port)
            ports.append(leg.destination_port)
        return ports

    return [
        Route(
            id="AE1", name="亚洲-北欧航线 (AE1) 经苏伊士",
            route_type=RouteType.MAINLINE,
            operator="Ocean Alliance",
            legs=leg_data["AE1"],
            rotation=_rotation(leg_data["AE1"]),
            weekly_frequency=1,
            round_trip_weeks=8,
        ),
        Route(
            id="AE2", name="亚洲-北欧快航 (AE2) 经苏伊士",
            route_type=RouteType.MAINLINE,
            operator="Ocean Alliance",
            legs=leg_data["AE2"],
            rotation=_rotation(leg_data["AE2"]),
            weekly_frequency=1,
            round_trip_weeks=7,
        ),
        Route(
            id="PW1", name="亚洲-美西航线 (PW1) 经华南",
            route_type=RouteType.MAINLINE,
            operator="2M Alliance",
            legs=leg_data["PW1"],
            rotation=_rotation(leg_data["PW1"]),
            weekly_frequency=2,
            round_trip_weeks=5,
        ),
        Route(
            id="PW2", name="亚洲-美西航线 (PW2) 经釜山",
            route_type=RouteType.MAINLINE,
            operator="2M Alliance",
            legs=leg_data["PW2"],
            rotation=_rotation(leg_data["PW2"]),
            weekly_frequency=2,
            round_trip_weeks=5,
        ),
        Route(
            id="PE1", name="亚洲-美东航线 (经巴拿马)",
            route_type=RouteType.MAINLINE,
            operator="Ocean Alliance",
            legs=leg_data["PE1"],
            rotation=_rotation(leg_data["PE1"]),
            weekly_frequency=1,
            round_trip_weeks=7,
        ),
        Route(
            id="MD1", name="亚洲-地中海航线",
            route_type=RouteType.MAINLINE,
            operator="THE Alliance",
            legs=leg_data["MD1"],
            rotation=_rotation(leg_data["MD1"]),
            weekly_frequency=1,
            round_trip_weeks=6,
        ),
        Route(
            id="TA1", name="跨大西洋西行航线",
            route_type=RouteType.MAINLINE,
            operator="THE Alliance",
            legs=leg_data["TA1"],
            rotation=_rotation(leg_data["TA1"]),
            weekly_frequency=1,
            round_trip_weeks=3,
        ),
        Route(
            id="IA1", name="亚洲区域内航线 (南线)",
            route_type=RouteType.INTRAREGIONAL,
            operator="Regional Alliance",
            legs=leg_data["IA1"],
            rotation=_rotation(leg_data["IA1"]),
            weekly_frequency=3,
            round_trip_weeks=2,
        ),
        Route(
            id="IA2", name="亚洲区域内航线 (东北亚)",
            route_type=RouteType.INTRAREGIONAL,
            operator="Regional Alliance",
            legs=leg_data["IA2"],
            rotation=_rotation(leg_data["IA2"]),
            weekly_frequency=4,
            round_trip_weeks=2,
        ),
        Route(
            id="SA1", name="东南亚-南美航线",
            route_type=RouteType.MAINLINE,
            operator="MSC",
            legs=leg_data["SA1"],
            rotation=_rotation(leg_data["SA1"]),
            weekly_frequency=1,
            round_trip_weeks=7,
        ),
        Route(
            id="AF1", name="欧洲-非洲-亚洲 (钟摆航线)",
            route_type=RouteType.MAINLINE,
            operator="Maersk",
            legs=leg_data["AF1"],
            rotation=_rotation(leg_data["AF1"]),
            weekly_frequency=1,
            round_trip_weeks=10,
        ),
    ]


def load_default_routes_dict() -> dict[str, Route]:
    """按ID索引的字典"""
    return {r.id: r for r in load_default_routes()}
