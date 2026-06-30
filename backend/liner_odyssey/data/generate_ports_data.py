"""港口数据生成脚本"""

import os

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "ports_data")


def B(id_, name, btype, length_m, depth_m, max_teu,
      crane_count=0, crane_efficiency=25.0):
    return (
        'Berth(id="%s", name="%s", '
        'berth_type=BerthType.%s, '
        "length_m=%s, depth_m=%s, "
        "max_vessel_size_teu=%s, "
        "crane_count=%s, "
        "crane_efficiency=%s, "
        "is_available=True)"
    ) % (id_, name, btype, length_m, depth_m, max_teu,
         crane_count, crane_efficiency)


def P(code, name, cn_name, lat, lon, region, country,
      berths, yard_capacity=0, dwell=72, truck_turn=30,
      charge_per_move=150, berth_charge=500, pilotage=2000,
      towage=3000, crane_eff=25.0, congestion=1.0,
      population=0, gdp=0.0, rail=True, road=True,
      routes=None, max_draft=15.0):
    bcode = "[\n        " + ",\n        ".join(berths) + ",\n    ]"
    rc = repr(routes or [])
    return (
        'Port(\n'
        '    code="%s",\n'
        '    name="%s",\n'
        '    name_cn="%s",\n'
        '    latitude=%s,\n'
        '    longitude=%s,\n'
        '    region=PortRegion.%s,\n'
        '    country="%s",\n'
        '    berths=%s,\n'
        '    max_draft_m=%s,\n'
        '    yard_capacity_teu=%s,\n'
        '    dwell_time_hours=%s,\n'
        '    truck_turn_time_min=%s,\n'
        '    port_charge_per_move=%s,\n'
        '    berth_charge_per_hour=%s,\n'
        '    pilotage_charge=%s,\n'
        '    towage_charge=%s,\n'
        '    avg_moves_per_hour_per_crane=%s,\n'
        '    congestion_factor=%s,\n'
        '    hinterland_population=%s,\n'
        '    hinterland_gdp_billion=%s,\n'
        '    rail_connectivity=%s,\n'
        '    road_connectivity=%s,\n'
        '    connected_routes=%s,\n'
        ')'
    ) % (code, name, cn_name, lat, lon, region, country,
         bcode, max_draft, yard_capacity, dwell, truck_turn,
         charge_per_move, berth_charge, pilotage, towage,
         crane_eff, congestion, population, gdp,
         repr(rail), repr(road), rc)


def write_group(filename, ports_code):
    path = os.path.join(OUTPUT_DIR, filename)
    title = filename.replace(".py", "").replace("_", " ").title()
    lines = ['''""" %s """

from ...domain.port import Port, Berth, BerthType, PortRegion


def load_ports():
    return [
        %s,
    ]
''' % (title, ",\n        ".join(ports_code))]
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)
    print("  OK: %s (%d ports)" % (filename, len(ports_code)))


def generate_all_ports():
    """生成全部区域港口数据"""
    an = _asia_north()
    write_group("asia_north.py", an)
    ase = _asia_southeast()
    write_group("asia_southeast.py", ase)
    me = _middle_east()
    write_group("middle_east.py", me)
    en = _europe_north()
    write_group("europe_north.py", en)
    em = _europe_med()
    write_group("europe_med.py", em)
    naw = _north_america_west()
    write_group("north_america_west.py", naw)
    nae = _north_america_east()
    write_group("north_america_east.py", nae)
    sa = _south_america()
    write_group("south_america.py", sa)
    af = _africa()
    write_group("africa.py", af)
    total = len(an)+len(ase)+len(me)+len(en)+len(em)+len(naw)+len(nae)+len(sa)+len(af)
    print(f"\nTotal: {total} ports generated across 9 region files")


def main():
    """生成所有港口数据文件"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    data = [
        ("asia_north.py", _asia_north()),
        ("asia_southeast.py", _asia_southeast()),
        ("middle_east.py", _middle_east()),
        ("europe_north.py", _europe_north()),
        ("europe_med.py", _europe_med()),
        ("north_america_west.py", _north_america_west()),
        ("north_america_east.py", _north_america_east()),
        ("south_america.py", _south_america()),
        ("africa.py", _africa()),
    ]

    total_ports = 0
    total_berths = 0
    for fname, ports in data:
        write_group(fname, ports)
        total_ports += len(ports)
        for p_code in ports:
            # count berths roughly
            total_berths += p_code.count("Berth(")

    print(f"\nDone! Total: {total_ports} ports across {len(data)} regions")
    print(f"Estimated total berths: {total_berths}")


if __name__ == "__main__":
    main()


if __name__ == "__main__":
    main()


def _asia_north():
    """东北亚港口"""
    p = []
    p.append(P("CNSHA", "Port of Shanghai", "上海港",
        31.2304, 121.4737, "ASIA_NORTH", "中国",
        [B("SHA-YSH1","洋山港四期-1","CONTAINER",400,16.5,25000,7,30),
         B("SHA-YSH2","洋山港四期-2","CONTAINER",400,16.5,25000,7,30),
         B("SHA-YSH3","洋山港四期-3","CONTAINER",400,16.5,25000,7,30),
         B("SHA-YSH4","洋山港四期-4","CONTAINER",400,16.5,25000,7,30),
         B("SHA-YSH5","洋山港四期-5","CONTAINER",400,16.5,25000,7,30),
         B("SHA-YSH6","洋山港四期-6","CONTAINER",400,16.5,25000,7,30),
         B("SHA-YSH7","洋山港四期-7","CONTAINER",400,16.5,25000,7,30),
         B("SHA-SHQ1","外高桥港区-1","CONTAINER",320,13.5,18000,5,28),
         B("SHA-SHQ2","外高桥港区-2","CONTAINER",320,13.5,18000,5,28),
         B("SHA-SHQ3","外高桥港区-3","CONTAINER",320,13.5,18000,5,28),
         B("SHA-SHQ4","外高桥港区-4","CONTAINER",320,13.5,18000,5,28),
         B("SHA-WGQ1","吴淞港区-1","CONTAINER",300,12.0,10000,4,25),
         B("SHA-WGQ2","吴淞港区-2","CONTAINER",300,12.0,10000,4,25)],
        yard_capacity=3000000,dwell=60,truck_turn=25,
        charge_per_move=180,berth_charge=600,pilotage=2500,towage=3500,
        crane_eff=30.0,congestion=1.05,
        population=42000000,gdp=680.0,rail=True,road=True,
        routes=["A_EX1","A_CN1","A_JP1","PNW1"],max_draft=16.5))
    p.append(P("CNNGB", "Port of Ningbo-Zhoushan", "宁波舟山港",
        29.8683, 121.5437, "ASIA_NORTH", "中国",
        [B("NB-DK1","穿山港区-1","CONTAINER",400,17.0,25000,6,30),
         B("NB-DK2","穿山港区-2","CONTAINER",400,17.0,25000,6,30),
         B("NB-DK3","穿山港区-3","CONTAINER",400,17.0,25000,6,30),
         B("NB-DK4","穿山港区-4","CONTAINER",400,17.0,25000,6,30),
         B("NB-DK5","穿山港区-5","CONTAINER",400,17.0,25000,6,30),
         B("NB-DK6","穿山港区-6","CONTAINER",400,17.0,25000,6,30),
         B("NB-BL1","北仑港区-1","MULTIPURPOSE",350,15.0,15000,4,25),
         B("NB-BL2","北仑港区-2","MULTIPURPOSE",350,15.0,15000,4,25),
         B("NB-JS1","金塘港区-1","CONTAINER",400,16.0,22000,5,28),
         B("NB-JS2","金塘港区-2","CONTAINER",400,16.0,22000,5,28),
         B("NB-MD1","梅山港区-1","CONTAINER",350,14.5,18000,4,26),
         B("NB-MD2","梅山港区-2","CONTAINER",350,14.5,18000,4,26)],
        yard_capacity=2500000,dwell=65,truck_turn=28,
        charge_per_move=165,berth_charge=550,pilotage=2400,towage=3200,
        crane_eff=28.0,congestion=1.1,
        population=8000000,gdp=240.0,rail=True,road=True,
        routes=["A_EX1","A_CN1","PNW1","PSW1"],max_draft=17.0))
    p.append(P("CNSNZ", "Port of Shenzhen", "深圳港",
        22.5431, 113.9885, "ASIA_NORTH", "中国",
        [B("SZ-YT1","盐田港区-1","CONTAINER",420,17.5,26000,8,32),
         B("SZ-YT2","盐田港区-2","CONTAINER",420,17.5,26000,8,32),
         B("SZ-YT3","盐田港区-3","CONTAINER",420,17.5,26000,8,32),
         B("SZ-YT4","盐田港区-4","CONTAINER",400,16.0,22000,6,30),
         B("SZ-YT5","盐田港区-5","CONTAINER",400,16.0,22000,6,30),
         B("SZ-SKW1","蛇口港区-1","CONTAINER",350,15.0,18000,5,28),
         B("SZ-SKW2","蛇口港区-2","CONTAINER",350,15.0,18000,5,28),
         B("SZ-CW1","赤湾港区-1","CONTAINER",330,14.5,15000,4,26),
         B("SZ-CW2","赤湾港区-2","CONTAINER",330,14.5,15000,4,26),
         B("SZ-DC1","大铲港区-1","CONTAINER",350,15.0,18000,5,28)],
        yard_capacity=2000000,dwell=60,truck_turn=25,
        charge_per_move=175,berth_charge=580,pilotage=2600,towage=3400,
        crane_eff=30.0,congestion=1.05,
        population=17000000,gdp=480.0,rail=True,road=True,
        routes=["A_EX1","A_CN1","PNW1","PSW1"],max_draft=17.5))
    p.append(P("CNQDG", "Port of Qingdao", "青岛港",
        36.0667, 120.3833, "ASIA_NORTH", "中国",
        [B("QD-QQ1","前湾港区-1","CONTAINER",400,17.0,25000,7,30),
         B("QD-QQ2","前湾港区-2","CONTAINER",400,17.0,25000,7,30),
         B("QD-QQ3","前湾港区-3","CONTAINER",400,17.0,25000,7,30),
         B("QD-QQ4","前湾港区-4","CONTAINER",400,17.0,25000,7,30),
         B("QD-QQ5","前湾港区-5","CONTAINER",400,16.0,22000,6,28),
         B("QD-QQ6","前湾港区-6","CONTAINER",400,16.0,22000,6,28),
         B("QD-DG1","董家口港区-1","CONTAINER",350,14.0,15000,4,25),
         B("QD-DG2","董家口港区-2","CONTAINER",350,14.0,15000,4,25)],
        yard_capacity=1800000,dwell=68,truck_turn=28,
        charge_per_move=160,berth_charge=520,pilotage=2300,towage=3100,
        crane_eff=28.0,congestion=1.08,
        population=9000000,gdp=230.0,rail=True,road=True,
        routes=["A_EX1","A_CN1","PNW1","PSW1"],max_draft=17.0))
    p.append(P("CNGZQ", "Port of Guangzhou", "广州港",
        23.0833, 113.4833, "ASIA_NORTH", "中国",
        [B("GZ-NS1","南沙港区-1","CONTAINER",380,16.5,24000,6,28),
         B("GZ-NS2","南沙港区-2","CONTAINER",380,16.5,24000,6,28),
         B("GZ-NS3","南沙港区-3","CONTAINER",380,16.5,24000,6,28),
         B("GZ-NS4","南沙港区-4","CONTAINER",380,16.5,24000,6,28),
         B("GZ-NS5","南沙港区-5","CONTAINER",380,16.5,24000,6,28),
         B("GZ-HP1","黄埔港区-1","CONTAINER",300,12.0,10000,4,25),
         B("GZ-HP2","黄埔港区-2","CONTAINER",300,12.0,10000,4,25),
         B("GZ-XT1","新塘港区-1","CONTAINER",280,11.0,8000,3,22)],
        yard_capacity=1600000,dwell=70,truck_turn=30,
        charge_per_move=155,berth_charge=500,pilotage=2200,towage=3000,
        crane_eff=27.0,congestion=1.1,
        population=15000000,gdp=400.0,rail=True,road=True,
        routes=["A_EX1","A_CN1","S_CNF1"],max_draft=16.5))
    p.append(P("CNTNG", "Port of Tianjin", "天津港",
        38.9833, 117.7833, "ASIA_NORTH", "中国",
        [B("TJ-DL1","东疆港区-1","CONTAINER",400,16.0,24000,6,28),
         B("TJ-DL2","东疆港区-2","CONTAINER",400,16.0,24000,6,28),
         B("TJ-DL3","东疆港区-3","CONTAINER",400,16.0,24000,6,28),
         B("TJ-DL4","东疆港区-4","CONTAINER",400,16.0,22000,6,28),
         B("TJ-NA1","北疆港区-1","CONTAINER",350,14.0,15000,5,25),
         B("TJ-NA2","北疆港区-2","CONTAINER",350,14.0,15000,5,25),
         B("TJ-NW1","南疆港区-1","MULTIPURPOSE",300,12.0,10000,3,22),
         B("TJ-DG1","大沽港区-1","CONTAINER",320,13.0,12000,4,24)],
        yard_capacity=1500000,dwell=72,truck_turn=30,
        charge_per_move=155,berth_charge=500,pilotage=2200,towage=3000,
        crane_eff=26.0,congestion=1.08,
        population=13000000,gdp=280.0,rail=True,road=True,
        routes=["A_EX1","A_CN1","PNW1"],max_draft=16.0))
    p.append(P("HKHKG", "Port of Hong Kong", "香港港",
        22.3193, 114.1694, "ASIA_NORTH", "中国香港",
        [B("HK-KT1","葵涌港区-1","CONTAINER",380,16.0,24000,7,30),
         B("HK-KT2","葵涌港区-2","CONTAINER",380,16.0,24000,7,30),
         B("HK-KT3","葵涌港区-3","CONTAINER",380,16.0,24000,7,30),
         B("HK-KT4","葵涌港区-4","CONTAINER",380,16.0,24000,7,30),
         B("HK-KT5","葵涌港区-5","CONTAINER",380,16.0,22000,6,28),
         B("HK-KT6","葵涌港区-6","CONTAINER",380,16.0,22000,6,28),
         B("HK-TKW1","青衣港区-1","CONTAINER",350,15.0,18000,5,26),
         B("HK-TKW2","青衣港区-2","CONTAINER",350,15.0,18000,5,26)],
        yard_capacity=1600000,dwell=55,truck_turn=22,
        charge_per_move=220,berth_charge=700,pilotage=3000,towage=4000,
        crane_eff=28.0,congestion=1.02,
        population=7500000,gdp=380.0,rail=True,road=True,
        routes=["A_EX1","A_CN1","S_CNF1","PNW1"],max_draft=16.0))
    p.append(P("KRPUS", "Port of Busan", "釜山港",
        35.1, 129.0333, "ASIA_NORTH", "韩国",
        [B("BS-SH1","新港-1","CONTAINER",400,17.0,25000,7,30),
         B("BS-SH2","新港-2","CONTAINER",400,17.0,25000,7,30),
         B("BS-SH3","新港-3","CONTAINER",400,17.0,25000,7,30),
         B("BS-SH4","新港-4","CONTAINER",400,17.0,25000,7,30),
         B("BS-SH5","新港-5","CONTAINER",400,16.0,22000,6,28),
         B("BS-SH6","新港-6","CONTAINER",400,16.0,22000,6,28),
         B("BS-GM1","甘川港区-1","CONTAINER",350,14.0,15000,5,26),
         B("BS-GM2","甘川港区-2","CONTAINER",350,14.0,15000,5,26),
         B("BS-YD1","影岛港区-1","CONTAINER",320,13.0,12000,4,24)],
        yard_capacity=1400000,dwell=55,truck_turn=25,
        charge_per_move=170,berth_charge=550,pilotage=2400,towage=3200,
        crane_eff=28.0,congestion=1.05,
        population=3500000,gdp=120.0,rail=True,road=True,
        routes=["A_EX1","A_JP1","PNW1","PSW1"],max_draft=17.0))
    p.append(P("JPYOK", "Port of Yokohama", "横滨港",
        35.4667, 139.6333, "ASIA_NORTH", "日本",
        [B("YK-HN1","本牧港区-1","CONTAINER",350,16.0,22000,5,26),
         B("YK-HN2","本牧港区-2","CONTAINER",350,16.0,22000,5,26),
         B("YK-HN3","本牧港区-3","CONTAINER",350,16.0,22000,5,26),
         B("YK-MZ1","瑞穗港区-1","CONTAINER",320,14.0,15000,4,25),
         B("YK-MZ2","瑞穗港区-2","CONTAINER",320,14.0,15000,4,25),
         B("YK-DK1","大黑港区-1","CONTAINER",350,15.0,18000,5,26),
         B("YK-DK2","大黑港区-2","CONTAINER",350,15.0,18000,5,26)],
        yard_capacity=800000,dwell=60,truck_turn=28,
        charge_per_move=220,berth_charge=700,pilotage=3000,towage=3800,
        crane_eff=25.0,congestion=1.0,
        population=3700000,gdp=180.0,rail=True,road=True,
        routes=["A_JP1","PNW1"],max_draft=16.0))
    p.append(P("JPTYO", "Port of Tokyo", "东京港",
        35.65, 139.7833, "ASIA_NORTH", "日本",
        [B("TY-OI1","大井港区-1","CONTAINER",350,15.0,20000,5,26),
         B("TY-OI2","大井港区-2","CONTAINER",350,15.0,20000,5,26),
         B("TY-OI3","大井港区-3","CONTAINER",350,15.0,20000,5,26),
         B("TY-KN1","品川港区-1","CONTAINER",320,14.0,15000,4,24),
         B("TY-KN2","品川港区-2","CONTAINER",320,14.0,15000,4,24),
         B("TY-AR1","青海港区-1","CONTAINER",350,14.5,18000,4,25)],
        yard_capacity=700000,dwell=60,truck_turn=28,
        charge_per_move=230,berth_charge=750,pilotage=3200,towage=4000,
        crane_eff=25.0,congestion=1.0,
        population=14000000,gdp=800.0,rail=True,road=True,
        routes=["A_JP1","PNW1"],max_draft=15.0))
    return p


def _asia_southeast():
    """东南亚港口"""
    p = []
    p.append(P("SGSIN", "Port of Singapore", "新加坡港",
        1.2643, 103.84, "ASIA_SOUTHEAST", "新加坡",
        [B("SG-TP1","大士港-1","CONTAINER",400,23.0,30000,8,35),
         B("SG-TP2","大士港-2","CONTAINER",400,23.0,30000,8,35),
         B("SG-TP3","大士港-3","CONTAINER",400,23.0,30000,8,35),
         B("SG-TP4","大士港-4","CONTAINER",400,23.0,30000,8,35),
         B("SG-TP5","大士港-5","CONTAINER",400,23.0,30000,8,35),
         B("SG-TP6","大士港-6","CONTAINER",400,23.0,30000,8,35),
         B("SG-KP1","岌巴港区-1","CONTAINER",380,18.0,25000,7,32),
         B("SG-KP2","岌巴港区-2","CONTAINER",380,18.0,25000,7,32),
         B("SG-KP3","岌巴港区-3","CONTAINER",380,18.0,25000,7,32),
         B("SG-KP4","岌巴港区-4","CONTAINER",380,18.0,25000,7,32),
         B("SG-BR1","布拉尼港区-1","CONTAINER",350,16.0,22000,6,28),
         B("SG-BR2","布拉尼港区-2","CONTAINER",350,16.0,22000,6,28),
         B("SG-PJ1","巴西班让港区-1","CONTAINER",380,18.0,25000,7,30),
         B("SG-PJ2","巴西班让港区-2","CONTAINER",380,18.0,25000,7,30),
         B("SG-PJ3","巴西班让港区-3","CONTAINER",380,18.0,25000,7,30)],
        yard_capacity=3500000,dwell=48,truck_turn=20,
        charge_per_move=200,berth_charge=650,pilotage=2800,towage=3500,
        crane_eff=32.0,congestion=1.02,
        population=5600000,gdp=400.0,rail=False,road=True,
        routes=["A_EX1","S_CNF1","F_IND1","MEA1","AUST1","SAF1"],
        max_draft=23.0))
    p.append(P("MYPKG", "Port of Klang", "巴生港",
        3.0, 101.4, "ASIA_SOUTHEAST", "马来西亚",
        [B("KG-NR1","北港-1","CONTAINER",380,16.0,22000,6,28),
         B("KG-NR2","北港-2","CONTAINER",380,16.0,22000,6,28),
         B("KG-NR3","北港-3","CONTAINER",380,16.0,22000,6,28),
         B("KG-NR4","北港-4","CONTAINER",380,16.0,22000,6,28),
         B("KG-WE1","西港-1","CONTAINER",400,17.0,25000,7,30),
         B("KG-WE2","西港-2","CONTAINER",400,17.0,25000,7,30),
         B("KG-WE3","西港-3","CONTAINER",400,17.0,25000,7,30),
         B("KG-WE4","西港-4","CONTAINER",400,17.0,25000,7,30),
         B("KG-WE5","西港-5","CONTAINER",400,17.0,25000,7,30),
         B("KG-SO1","南港-1","MULTIPURPOSE",320,13.0,12000,4,24)],
        yard_capacity=1800000,dwell=60,truck_turn=28,
        charge_per_move=140,berth_charge=450,pilotage=2000,towage=2800,
        crane_eff=27.0,congestion=1.05,
        population=2000000,gdp=40.0,rail=True,road=True,
        routes=["A_EX1","S_CNF1","F_IND1","MEA1"],max_draft=17.0))
    p.append(P("MYTPP", "Port of Tanjung Pelepas", "丹戎帕拉帕斯港",
        1.3833, 103.5333, "ASIA_SOUTHEAST", "马来西亚",
        [B("TP-PH1","一期-1","CONTAINER",360,16.0,22000,6,28),
         B("TP-PH2","一期-2","CONTAINER",360,16.0,22000,6,28),
         B("TP-PH3","一期-3","CONTAINER",360,16.0,22000,6,28),
         B("TP-PH4","一期-4","CONTAINER",360,16.0,22000,6,28),
         B("TP-PH5","一期-5","CONTAINER",360,16.0,22000,6,28),
         B("TP-PH6","一期-6","CONTAINER",360,16.0,22000,6,28)],
        yard_capacity=1200000,dwell=58,truck_turn=26,
        charge_per_move=130,berth_charge=420,pilotage=1800,towage=2600,
        crane_eff=27.0,congestion=1.0,
        population=500000,gdp=10.0,rail=False,road=True,
        routes=["A_EX1","S_CNF1","F_IND1"],max_draft=16.0))
    p.append(P("IDJKT", "Port of Tanjung Priok", "雅加达港",
        -6.1, 106.8833, "ASIA_SOUTHEAST", "印度尼西亚",
        [B("JK-PR1","一期集装箱-1","CONTAINER",320,14.0,15000,5,25),
         B("JK-PR2","一期集装箱-2","CONTAINER",320,14.0,15000,5,25),
         B("JK-PR3","一期集装箱-3","CONTAINER",320,14.0,15000,5,25),
         B("JK-PR4","二期集装箱-1","CONTAINER",350,15.0,20000,5,26),
         B("JK-PR5","二期集装箱-2","CONTAINER",350,15.0,20000,5,26),
         B("JK-PR6","二期集装箱-3","CONTAINER",350,15.0,20000,5,26),
         B("JK-PR7","二期集装箱-4","CONTAINER",350,15.0,20000,5,26)],
        yard_capacity=900000,dwell=72,truck_turn=35,
        charge_per_move=130,berth_charge=420,pilotage=1800,towage=2500,
        crane_eff=24.0,congestion=1.2,
        population=10000000,gdp=200.0,rail=False,road=True,
        routes=["S_CNF1","AUST1","F_IND1"],max_draft=15.0))
    p.append(P("VNHPH", "Port of Hai Phong", "海防港",
        20.8667, 106.6833, "ASIA_SOUTHEAST", "越南",
        [B("HP-LC1","沥县港区-1","CONTAINER",300,12.0,10000,4,24),
         B("HP-LC2","沥县港区-2","CONTAINER",300,12.0,10000,4,24),
         B("HP-LC3","沥县港区-3","CONTAINER",300,12.0,10000,4,24),
         B("HP-CT1","蔡兰港区-1","CONTAINER",280,11.0,8000,3,22),
         B("HP-CT2","蔡兰港区-2","CONTAINER",280,11.0,8000,3,22)],
        yard_capacity=500000,dwell=72,truck_turn=35,
        charge_per_move=110,berth_charge=350,pilotage=1500,towage=2000,
        crane_eff=22.0,congestion=1.15,
        population=2000000,gdp=20.0,rail=True,road=True,
        routes=["S_CNF1","A_CN1"],max_draft=12.0))
    return p


def _middle_east():
    """中东港口"""
    p = []
    p.append(P("AEJEA", "Port of Jebel Ali", "杰贝阿里港",
        25.005, 55.06, "MIDDLE_EAST", "阿联酋",
        [B("JA-T1","T1-1","CONTAINER",400,18.0,25000,7,30),
         B("JA-T2","T1-2","CONTAINER",400,18.0,25000,7,30),
         B("JA-T3","T1-3","CONTAINER",400,18.0,25000,7,30),
         B("JA-T4","T1-4","CONTAINER",400,18.0,25000,7,30),
         B("JA-T5","T2-1","CONTAINER",400,18.0,25000,7,30),
         B("JA-T6","T2-2","CONTAINER",400,18.0,25000,7,30),
         B("JA-T7","T2-3","CONTAINER",400,18.0,25000,7,30),
         B("JA-T8","T2-4","CONTAINER",400,18.0,25000,7,30),
         B("JA-T9","T3-1","CONTAINER",400,18.0,25000,7,30),
         B("JA-T10","T3-2","CONTAINER",400,18.0,25000,7,30),
         B("JA-T11","T3-3","CONTAINER",400,18.0,25000,7,30)],
        yard_capacity=2000000,dwell=55,truck_turn=25,
        charge_per_move=190,berth_charge=600,pilotage=3000,towage=3500,
        crane_eff=28.0,congestion=1.05,
        population=3000000,gdp=180.0,rail=False,road=True,
        routes=["MEA1","F_IND1","A_EX1"],max_draft=18.0))
    p.append(P("SAAWB", "Port of King Abdullah", "阿卜杜拉国王港",
        22.45, 39.05, "MIDDLE_EAST", "沙特阿拉伯",
        [B("KA-B1","集装箱-1","CONTAINER",400,17.0,22000,6,28),
         B("KA-B2","集装箱-2","CONTAINER",400,17.0,22000,6,28),
         B("KA-B3","集装箱-3","CONTAINER",400,17.0,22000,6,28),
         B("KA-B4","集装箱-4","CONTAINER",400,17.0,22000,6,28),
         B("KA-B5","集装箱-5","CONTAINER",400,17.0,22000,6,28)],
        yard_capacity=1000000,dwell=60,truck_turn=30,
        charge_per_move=170,berth_charge=550,pilotage=2500,towage=3000,
        crane_eff=26.0,congestion=1.0,
        population=1000000,gdp=50.0,rail=True,road=True,
        routes=["MEA1","F_IND1"],max_draft=17.0))
    p.append(P("SAJED", "Port of Jeddah", "吉达港",
        21.4833, 39.1833, "MIDDLE_EAST", "沙特阿拉伯",
        [B("JD-B1","北港-1","CONTAINER",350,16.0,20000,5,26),
         B("JD-B2","北港-2","CONTAINER",350,16.0,20000,5,26),
         B("JD-B3","北港-3","CONTAINER",350,16.0,20000,5,26),
         B("JD-B4","南港-1","CONTAINER",380,16.5,22000,6,28),
         B("JD-B5","南港-2","CONTAINER",380,16.5,22000,6,28),
         B("JD-B6","南港-3","CONTAINER",380,16.5,22000,6,28)],
        yard_capacity=900000,dwell=60,truck_turn=30,
        charge_per_move=165,berth_charge=530,pilotage=2400,towage=3000,
        crane_eff=26.0,congestion=1.05,
        population=4000000,gdp=80.0,rail=False,road=True,
        routes=["MEA1","SAF1","F_IND1"],max_draft=16.5))
    p.append(P("OMSLD", "Port of Salalah", "塞拉莱港",
        16.95, 54.0167, "MIDDLE_EAST", "阿曼",
        [B("SL-B1","集装箱-1","CONTAINER",350,16.0,20000,5,26),
         B("SL-B2","集装箱-2","CONTAINER",350,16.0,20000,5,26),
         B("SL-B3","集装箱-3","CONTAINER",350,16.0,20000,5,26),
         B("SL-B4","集装箱-4","CONTAINER",350,16.0,20000,5,26)],
        yard_capacity=700000,dwell=55,truck_turn=25,
        charge_per_move=150,berth_charge=480,pilotage=2000,towage=2500,
        crane_eff=26.0,congestion=1.0,
        population=300000,gdp=5.0,rail=False,road=True,
        routes=["MEA1","F_IND1","SAF1"],max_draft=16.0))
    return p


def _europe_north():
    """北欧港口"""
    p = []
    p.append(P("NLRTM", "Port of Rotterdam", "鹿特丹港",
        51.9167, 4.5, "EUROPE_NORTH", "荷兰",
        [B("RT-MV1","马斯弗拉克特-1","CONTAINER",430,20.0,30000,8,32),
         B("RT-MV2","马斯弗拉克特-2","CONTAINER",430,20.0,30000,8,32),
         B("RT-MV3","马斯弗拉克特-3","CONTAINER",430,20.0,30000,8,32),
         B("RT-MV4","马斯弗拉克特-4","CONTAINER",430,20.0,30000,8,32),
         B("RT-MV5","马斯弗拉克特-5","CONTAINER",430,20.0,30000,8,32),
         B("RT-AMS1","阿姆斯特丹港区-1","CONTAINER",350,16.0,18000,5,26),
         B("RT-AMS2","阿姆斯特丹港区-2","CONTAINER",350,16.0,18000,5,26)],
        yard_capacity=2500000,dwell=55,truck_turn=25,
        charge_per_move=220,berth_charge=700,pilotage=3500,towage=4000,
        crane_eff=30.0,congestion=1.02,
        population=2000000,gdp=120.0,rail=True,road=True,
        routes=["EUR_N1","EUR_M1","A_EX1","MEA1"],max_draft=20.0))
    p.append(P("DEHAM", "Port of Hamburg", "汉堡港",
        53.55, 9.9833, "EUROPE_NORTH", "德国",
        [B("HH-BW1","Burchardkai-1","CONTAINER",380,16.5,22000,6,28),
         B("HH-BW2","Burchardkai-2","CONTAINER",380,16.5,22000,6,28),
         B("HH-BW3","Burchardkai-3","CONTAINER",380,16.5,22000,6,28),
         B("HH-BW4","Burchardkai-4","CONTAINER",380,16.5,22000,6,28),
         B("HH-EU1","Eurogate-1","CONTAINER",400,17.0,25000,6,30),
         B("HH-EU2","Eurogate-2","CONTAINER",400,17.0,25000,6,30),
         B("HH-EU3","Eurogate-3","CONTAINER",400,17.0,25000,6,30),
         B("HH-EU4","Eurogate-4","CONTAINER",400,17.0,22000,6,28)],
        yard_capacity=1800000,dwell=58,truck_turn=28,
        charge_per_move=210,berth_charge=680,pilotage=3200,towage=3800,
        crane_eff=28.0,congestion=1.05,
        population=1800000,gdp=100.0,rail=True,road=True,
        routes=["EUR_N1","EUR_M1","A_EX1","MEA1"],max_draft=17.0))
    p.append(P("BEANR", "Port of Antwerp-Bruges", "安特卫普-布鲁日港",
        51.2667, 4.3333, "EUROPE_NORTH", "比利时",
        [B("AN-DG1","Deurganck-1","CONTAINER",420,18.0,26000,7,32),
         B("AN-DG2","Deurganck-2","CONTAINER",420,18.0,26000,7,32),
         B("AN-DG3","Deurganck-3","CONTAINER",420,18.0,26000,7,32),
         B("AN-DG4","Deurganck-4","CONTAINER",420,18.0,26000,7,32),
         B("AN-DG5","Deurganck-5","CONTAINER",420,18.0,26000,7,32),
         B("AN-CH1","Churchill-1","CONTAINER",360,16.0,20000,5,26),
         B("AN-CH2","Churchill-2","CONTAINER",360,16.0,20000,5,26),
         B("AN-CH3","Churchill-3","CONTAINER",360,16.0,20000,5,26),
         B("AN-ZB1","泽布吕赫-1","CONTAINER",380,16.5,22000,5,28),
         B("AN-ZB2","泽布吕赫-2","CONTAINER",380,16.5,22000,5,28)],
        yard_capacity=2000000,dwell=55,truck_turn=25,
        charge_per_move=200,berth_charge=650,pilotage=3000,towage=3600,
        crane_eff=28.0,congestion=1.03,
        population=1000000,gdp=60.0,rail=True,road=True,
        routes=["EUR_N1","EUR_M1","A_EX1","MEA1"],max_draft=18.0))
    p.append(P("FRLEH", "Port of Le Havre", "勒阿弗尔港",
        49.4833, 0.1167, "EUROPE_NORTH", "法国",
        [B("LH-PO1","Porte Oceane-1","CONTAINER",380,16.0,22000,5,26),
         B("LH-PO2","Porte Oceane-2","CONTAINER",380,16.0,22000,5,26),
         B("LH-PO3","Porte Oceane-3","CONTAINER",380,16.0,22000,5,26),
         B("LH-GR1","Grand Canal-1","CONTAINER",350,15.0,18000,4,25),
         B("LH-GR2","Grand Canal-2","CONTAINER",350,15.0,18000,4,25)],
        yard_capacity=800000,dwell=60,truck_turn=30,
        charge_per_move=195,berth_charge=620,pilotage=3000,towage=3500,
        crane_eff=26.0,congestion=1.05,
        population=300000,gdp=20.0,rail=True,road=True,
        routes=["EUR_N1","EUR_M1","A_EX1"],max_draft=16.0))
    p.append(P("GBLON", "Port of London", "伦敦港",
        51.5, 0.0833, "EUROPE_NORTH", "英国",
        [B("LD-TB1","泰晤士港-1","CONTAINER",350,14.0,15000,4,24),
         B("LD-TB2","泰晤士港-2","CONTAINER",350,14.0,15000,4,24),
         B("LD-TB3","泰晤士港-3","CONTAINER",350,14.0,15000,4,24),
         B("LD-TB4","泰晤士港-4","CONTAINER",350,14.0,15000,4,24)],
        yard_capacity=600000,dwell=65,truck_turn=32,
        charge_per_move=230,berth_charge=750,pilotage=3500,towage=4000,
        crane_eff=24.0,congestion=1.0,
        population=9000000,gdp=500.0,rail=True,road=True,
        routes=["EUR_N1","A_EX1"],max_draft=14.0))
    return p


def _europe_med():
    """地中海港口"""
    p = []
    p.append(P("GRPIR", "Port of Piraeus", "比雷埃夫斯港",
        37.95, 23.6333, "EUROPE_MEDITERRANEAN", "希腊",
        [B("PI-CT1","中远码头-1","CONTAINER",400,18.0,25000,7,32),
         B("PI-CT2","中远码头-2","CONTAINER",400,18.0,25000,7,32),
         B("PI-CT3","中远码头-3","CONTAINER",400,18.0,25000,7,32),
         B("PI-CT4","中远码头-4","CONTAINER",400,18.0,25000,7,32),
         B("PI-SE1","SECT码头-1","CONTAINER",350,16.0,20000,5,26),
         B("PI-SE2","SECT码头-2","CONTAINER",350,16.0,20000,5,26),
         B("PI-SE3","SECT码头-3","CONTAINER",350,16.0,20000,5,26),
         B("PI-SE4","SECT码头-4","CONTAINER",350,16.0,20000,5,26)],
        yard_capacity=1200000,dwell=50,truck_turn=22,
        charge_per_move=180,berth_charge=580,pilotage=2800,towage=3200,
        crane_eff=28.0,congestion=1.02,
        population=3000000,gdp=50.0,rail=True,road=True,
        routes=["EUR_M1","A_EX1","S_CNF1"],max_draft=18.0))
    p.append(P("ESBCN", "Port of Barcelona", "巴塞罗那港",
        41.35, 2.1667, "EUROPE_MEDITERRANEAN", "西班牙",
        [B("BC-PR1","集装箱-1","CONTAINER",350,16.0,20000,5,26),
         B("BC-PR2","集装箱-2","CONTAINER",350,16.0,20000,5,26),
         B("BC-PR3","集装箱-3","CONTAINER",350,16.0,20000,5,26),
         B("BC-PR4","集装箱-4","CONTAINER",350,16.0,20000,5,26),
         B("BC-PR5","集装箱-5","CONTAINER",350,16.0,20000,5,26)],
        yard_capacity=800000,dwell=58,truck_turn=28,
        charge_per_move=190,berth_charge=600,pilotage=2800,towage=3300,
        crane_eff=26.0,congestion=1.03,
        population=5000000,gdp=150.0,rail=True,road=True,
        routes=["EUR_M1","A_EX1"],max_draft=16.0))
    p.append(P("ITGOA", "Port of Genoa", "热那亚港",
        44.4167, 8.9167, "EUROPE_MEDITERRANEAN", "意大利",
        [B("GE-B1","集装箱-1","CONTAINER",350,15.0,18000,5,25),
         B("GE-B2","集装箱-2","CONTAINER",350,15.0,18000,5,25),
         B("GE-B3","集装箱-3","CONTAINER",350,15.0,18000,5,25),
         B("GE-B4","集装箱-4","CONTAINER",350,15.0,18000,5,25)],
        yard_capacity=600000,dwell=62,truck_turn=30,
        charge_per_move=200,berth_charge=650,pilotage=3000,towage=3500,
        crane_eff=25.0,congestion=1.08,
        population=600000,gdp=30.0,rail=True,road=True,
        routes=["EUR_M1","A_EX1"],max_draft=15.0))
    p.append(P("TRISK", "Port of Ambarli", "安巴尔利港",
        41.0, 28.6833, "EUROPE_MEDITERRANEAN", "土耳其",
        [B("AM-B1","集装箱-1","CONTAINER",320,14.0,15000,4,24),
         B("AM-B2","集装箱-2","CONTAINER",320,14.0,15000,4,24),
         B("AM-B3","集装箱-3","CONTAINER",320,14.0,15000,4,24),
         B("AM-B4","集装箱-4","CONTAINER",320,14.0,15000,4,24)],
        yard_capacity=500000,dwell=65,truck_turn=32,
        charge_per_move=140,berth_charge=450,pilotage=2000,towage=2500,
        crane_eff=23.0,congestion=1.1,
        population=15000000,gdp=200.0,rail=True,road=True,
        routes=["EUR_M1","MEA1"],max_draft=14.0))
    return p


def _north_america_west():
    """美西港口"""
    p = []
    p.append(P("USLAX", "Port of Los Angeles", "洛杉矶港",
        33.7333, -118.2667, "NORTH_AMERICA_WEST", "美国",
        [B("LA-APM","APM码头","CONTAINER",400,16.0,22000,7,30),
         B("LA-ETS","Everport码头","CONTAINER",380,16.0,22000,6,28),
         B("LA-YTI","YTI码头","CONTAINER",380,15.0,18000,5,26),
         B("LA-TTI","TTI码头","CONTAINER",400,16.0,22000,6,28),
         B("LA-WB","西盆地-1","CONTAINER",350,15.0,18000,5,26),
         B("LA-WB2","西盆地-2","CONTAINER",350,15.0,18000,5,26),
         B("LA-CT1","中国码头-1","CONTAINER",380,16.0,22000,6,28),
         B("LA-CT2","中国码头-2","CONTAINER",380,16.0,22000,6,28),
         B("LA-FM1","Fenix Marine-1","CONTAINER",380,16.0,22000,6,28),
         B("LA-FM2","Fenix Marine-2","CONTAINER",380,16.0,22000,6,28)],
        yard_capacity=1800000,dwell=55,truck_turn=25,
        charge_per_move=250,berth_charge=800,pilotage=4000,towage=4500,
        crane_eff=28.0,congestion=1.1,
        population=18000000,gdp=800.0,rail=True,road=True,
        routes=["PSW1","PNW1"],max_draft=16.0))
    p.append(P("USLGB", "Port of Long Beach", "长滩港",
        33.7667, -118.2167, "NORTH_AMERICA_WEST", "美国",
        [B("LB-PCT","PCT码头","CONTAINER",400,16.0,22000,7,30),
         B("LB-TTI","TTI码头","CONTAINER",400,16.0,22000,7,30),
         B("LB-LBCT","LBCT码头","CONTAINER",400,16.0,22000,6,28),
         B("LB-P2","Pier-2","CONTAINER",380,15.0,18000,5,26),
         B("LB-P3","Pier-3","CONTAINER",380,15.0,18000,5,26),
         B("LB-P4","Pier-4","CONTAINER",380,15.0,18000,5,26),
         B("LB-P5","Pier-5","CONTAINER",380,15.0,18000,5,26),
         B("LB-P6","Pier-6","CONTAINER",380,15.0,18000,5,26)],
        yard_capacity=1600000,dwell=55,truck_turn=25,
        charge_per_move=245,berth_charge=780,pilotage=4000,towage=4500,
        crane_eff=28.0,congestion=1.08,
        population=500000,gdp=35.0,rail=True,road=True,
        routes=["PSW1","PNW1"],max_draft=16.0))
    p.append(P("CABCT", "Port of Vancouver", "温哥华港",
        49.2833, -123.1167, "NORTH_AMERICA_WEST", "加拿大",
        [B("VN-CT1","Centerm-1","CONTAINER",350,15.5,18000,5,26),
         B("VN-CT2","Centerm-2","CONTAINER",350,15.5,18000,5,26),
         B("VN-CT3","Centerm-3","CONTAINER",350,15.5,18000,5,26),
         B("VN-DP1","Deltaport-1","CONTAINER",380,16.0,22000,5,28),
         B("VN-DP2","Deltaport-2","CONTAINER",380,16.0,22000,5,28),
         B("VN-DP3","Deltaport-3","CONTAINER",380,16.0,22000,5,28)],
        yard_capacity=800000,dwell=58,truck_turn=28,
        charge_per_move=190,berth_charge=600,pilotage=3500,towage=3800,
        crane_eff=26.0,congestion=1.02,
        population=2500000,gdp=120.0,rail=True,road=True,
        routes=["PNW1","PSW1"],max_draft=16.0))
    p.append(P("USSEA", "Port of Seattle", "西雅图港",
        47.6, -122.3333, "NORTH_AMERICA_WEST", "美国",
        [B("SE-T18","Terminal-18","CONTAINER",350,15.0,18000,5,26),
         B("SE-T5","Terminal-5","CONTAINER",380,15.5,20000,5,27),
         B("SE-T30","Terminal-30","CONTAINER",320,14.0,15000,4,25)],
        yard_capacity=500000,dwell=60,truck_turn=28,
        charge_per_move=220,berth_charge=700,pilotage=3800,towage=4000,
        crane_eff=26.0,congestion=1.0,
        population=4000000,gdp=200.0,rail=True,road=True,
        routes=["PNW1","PSW1"],max_draft=15.5))
    return p


def _north_america_east():
    """美东港口"""
    p = []
    p.append(P("USNYC", "Port of New York and New Jersey", "纽约新泽西港",
        40.6667, -74.0667, "NORTH_AMERICA_EAST", "美国",
        [B("NY-PNCT","PNCT码头","CONTAINER",380,15.0,18000,6,28),
         B("NY-MA1","Maher-1","CONTAINER",380,15.0,18000,6,28),
         B("NY-MA2","Maher-2","CONTAINER",380,15.0,18000,6,28),
         B("NY-MA3","Maher-3","CONTAINER",380,15.0,18000,6,28),
         B("NY-APM","APM码头","CONTAINER",380,15.0,18000,6,28),
         B("NY-RED","Red Hook-1","CONTAINER",320,13.0,12000,4,24),
         B("NY-GCT1","GCT Bayonne-1","CONTAINER",350,14.5,15000,5,26),
         B("NY-GCT2","GCT Bayonne-2","CONTAINER",350,14.5,15000,5,26)],
        yard_capacity=1400000,dwell=58,truck_turn=28,
        charge_per_move=280,berth_charge=900,pilotage=4500,towage=5000,
        crane_eff=27.0,congestion=1.08,
        population=20000000,gdp=900.0,rail=True,road=True,
        routes=["PSE1","PSW1","EUR_N1"],max_draft=15.5))
    p.append(P("USSAV", "Port of Savannah", "萨凡纳港",
        32.0833, -81.0833, "NORTH_AMERICA_EAST", "美国",
        [B("SV-GCT1","Garden City-1","CONTAINER",380,14.5,18000,6,28),
         B("SV-GCT2","Garden City-2","CONTAINER",380,14.5,18000,6,28),
         B("SV-GCT3","Garden City-3","CONTAINER",380,14.5,18000,6,28),
         B("SV-GCT4","Garden City-4","CONTAINER",380,14.5,18000,6,28),
         B("SV-GCT5","Garden City-5","CONTAINER",380,14.5,18000,6,28),
         B("SV-GCT6","Garden City-6","CONTAINER",380,14.5,18000,6,28),
         B("SV-GCT7","Garden City-7","CONTAINER",380,14.5,18000,6,28),
         B("SV-GCT8","Garden City-8","CONTAINER",380,14.5,18000,6,28)],
        yard_capacity=1200000,dwell=55,truck_turn=25,
        charge_per_move=220,berth_charge=700,pilotage=4000,towage=4500,
        crane_eff=28.0,congestion=1.02,
        population=500000,gdp=25.0,rail=True,road=True,
        routes=["PSE1","PSW1"],max_draft=14.5))
    p.append(P("USCHS", "Port of Charleston", "查尔斯顿港",
        32.7833, -79.9333, "NORTH_AMERICA_EAST", "美国",
        [B("CH-WC1","Wando Welch-1","CONTAINER",380,15.0,18000,5,27),
         B("CH-WC2","Wando Welch-2","CONTAINER",380,15.0,18000,5,27),
         B("CH-WC3","Wando Welch-3","CONTAINER",380,15.0,18000,5,27),
         B("CH-HL1","Hugh Leatherman-1","CONTAINER",400,16.0,22000,6,28),
         B("CH-HL2","Hugh Leatherman-2","CONTAINER",400,16.0,22000,6,28)],
        yard_capacity=600000,dwell=55,truck_turn=25,
        charge_per_move=210,berth_charge=680,pilotage=3800,towage=4200,
        crane_eff=27.0,congestion=1.0,
        population=800000,gdp=40.0,rail=True,road=True,
        routes=["PSE1"],max_draft=16.0))
    p.append(P("USNOR", "Port of Norfolk", "诺福克港",
        36.85, -76.2833, "NORTH_AMERICA_EAST", "美国",
        [B("NF-NIT1","NIT-1","CONTAINER",380,15.0,18000,5,26),
         B("NF-NIT2","NIT-2","CONTAINER",380,15.0,18000,5,26),
         B("NF-NIT3","NIT-3","CONTAINER",380,15.0,18000,5,26),
         B("NF-NIT4","NIT-4","CONTAINER",380,15.0,18000,5,26),
         B("NF-VIG1","VIG-1","CONTAINER",350,14.5,15000,4,25)],
        yard_capacity=500000,dwell=58,truck_turn=28,
        charge_per_move=200,berth_charge=650,pilotage=3800,towage=4200,
        crane_eff=26.0,congestion=1.0,
        population=1700000,gdp=70.0,rail=True,road=True,
        routes=["PSE1","EUR_N1"],max_draft=15.0))
    return p


def _south_america():
    """南美港口"""
    p = []
    p.append(P("BRSSZ", "Port of Santos", "桑托斯港",
        -23.9333, -46.3333, "SOUTH_AMERICA", "巴西",
        [B("ST-CON1","集装箱码头-1","CONTAINER",350,14.0,15000,5,25),
         B("ST-CON2","集装箱码头-2","CONTAINER",350,14.0,15000,5,25),
         B("ST-CON3","集装箱码头-3","CONTAINER",350,14.0,15000,5,25),
         B("ST-CON4","集装箱码头-4","CONTAINER",350,14.0,15000,5,25),
         B("ST-CON5","集装箱码头-5","CONTAINER",350,14.0,15000,5,25),
         B("ST-TBG1","Tecon-1","CONTAINER",320,13.0,12000,4,24),
         B("ST-TBG2","Tecon-2","CONTAINER",320,13.0,12000,4,24)],
        yard_capacity=800000,dwell=72,truck_turn=35,
        charge_per_move=120,berth_charge=380,pilotage=1800,towage=2200,
        crane_eff=24.0,congestion=1.15,
        population=4000000,gdp=60.0,rail=True,road=True,
        routes=["SAF1","S_CNF1"],max_draft=14.0))
    p.append(P("CLSAI", "Port of San Antonio", "圣安东尼奥港",
        -33.6, -71.6167, "SOUTH_AMERICA", "智利",
        [B("SA-B1","集装箱-1","CONTAINER",320,13.0,12000,4,24),
         B("SA-B2","集装箱-2","CONTAINER",320,13.0,12000,4,24),
         B("SA-B3","集装箱-3","CONTAINER",320,13.0,12000,4,24),
         B("SA-B4","集装箱-4","CONTAINER",320,13.0,12000,4,24)],
        yard_capacity=400000,dwell=68,truck_turn=32,
        charge_per_move=130,berth_charge=400,pilotage=2000,towage=2500,
        crane_eff=23.0,congestion=1.05,
        population=400000,gdp=8.0,rail=False,road=True,
        routes=["SAF1","PSW1"],max_draft=13.0))
    p.append(P("PEBUE", "Port of Callao", "卡亚俄港",
        -12.0333, -77.1333, "SOUTH_AMERICA", "秘鲁",
        [B("CA-B1","北码头-1","CONTAINER",300,12.0,10000,4,22),
         B("CA-B2","北码头-2","CONTAINER",300,12.0,10000,4,22),
         B("CA-B3","南码头-1","CONTAINER",320,13.0,12000,4,24),
         B("CA-B4","南码头-2","CONTAINER",320,13.0,12000,4,24)],
        yard_capacity=300000,dwell=72,truck_turn=35,
        charge_per_move=110,berth_charge=350,pilotage=1800,towage=2200,
        crane_eff=22.0,congestion=1.1,
        population=10000000,gdp=120.0,rail=False,road=True,
        routes=["SAF1","PSW1"],max_draft=13.0))
    p.append(P("ARBUE", "Port of Buenos Aires", "布宜诺斯艾利斯港",
        -34.6, -58.3667, "SOUTH_AMERICA", "阿根廷",
        [B("BA-B1","集装箱-1","CONTAINER",300,11.0,8000,3,22),
         B("BA-B2","集装箱-2","CONTAINER",300,11.0,8000,3,22),
         B("BA-B3","集装箱-3","CONTAINER",300,11.0,8000,3,22)],
        yard_capacity=300000,dwell=75,truck_turn=38,
        charge_per_move=125,berth_charge=380,pilotage=1800,towage=2500,
        crane_eff=22.0,congestion=1.15,
        population=15000000,gdp=250.0,rail=True,road=True,
        routes=["SAF1","EUR_M1"],max_draft=11.0))
    return p


def _africa():
    """非洲港口"""
    p = []
    p.append(P("ZADUR", "Port of Durban", "德班港",
        -29.8667, 31.0167, "AFRICA_EAST", "南非",
        [B("DR-P1","Pier-1","CONTAINER",350,14.0,15000,5,25),
         B("DR-P2","Pier-2","CONTAINER",350,14.0,15000,5,25),
         B("DR-P3","Pier-3","CONTAINER",350,14.0,15000,5,25),
         B("DR-P4","Pier-4","CONTAINER",350,14.0,15000,5,25),
         B("DR-P5","Pier-5","CONTAINER",350,14.0,15000,5,25),
         B("DR-P6","Pier-6","CONTAINER",350,14.0,15000,5,25)],
        yard_capacity=700000,dwell=72,truck_turn=35,
        charge_per_move=130,berth_charge=420,pilotage=2000,towage=2500,
        crane_eff=24.0,congestion=1.15,
        population=3500000,gdp=30.0,rail=True,road=True,
        routes=["SAF1","MEA1","F_IND1"],max_draft=14.0))
    p.append(P("EGALY", "Port of Alexandria", "亚历山大港",
        31.2, 29.9167, "AFRICA_EAST", "埃及",
        [B("AL-B1","集装箱-1","CONTAINER",320,13.0,12000,4,24),
         B("AL-B2","集装箱-2","CONTAINER",320,13.0,12000,4,24),
         B("AL-B3","集装箱-3","CONTAINER",320,13.0,12000,4,24),
         B("AL-B4","集装箱-4","CONTAINER",320,13.0,12000,4,24),
         B("AL-B5","集装箱-5","CONTAINER",320,13.0,12000,4,24)],
        yard_capacity=500000,dwell=72,truck_turn=35,
        charge_per_move=130,berth_charge=420,pilotage=2000,towage=2500,
        crane_eff=23.0,congestion=1.2,
        population=5000000,gdp=50.0,rail=True,road=True,
        routes=["MEA1","SAF1","EUR_M1"],max_draft=13.0))
    p.append(P("MGTNR", "Port of Toamasina", "图阿马西纳港",
        -18.15, 49.4, "AFRICA_EAST", "马达加斯加",
        [B("TM-B1","集装箱-1","CONTAINER",250,10.0,5000,2,18),
         B("TM-B2","集装箱-2","CONTAINER",250,10.0,5000,2,18)],
        yard_capacity=100000,dwell=80,truck_turn=40,
        charge_per_move=110,berth_charge=350,pilotage=1500,towage=2000,
        crane_eff=18.0,congestion=1.2,
        population=300000,gdp=2.0,rail=False,road=True,
        routes=["SAF1","F_IND1"],max_draft=10.0))
    p.append(P("CIVRI", "Port of Abidjan", "阿比让港",
        5.3167, -4.0333, "AFRICA_WEST", "科特迪瓦",
        [B("AB-B1","集装箱-1","CONTAINER",300,12.0,10000,4,22),
         B("AB-B2","集装箱-2","CONTAINER",300,12.0,10000,4,22),
         B("AB-B3","集装箱-3","CONTAINER",300,12.0,10000,4,22),
         B("AB-B4","集装箱-4","CONTAINER",300,12.0,10000,4,22)],
        yard_capacity=400000,dwell=72,truck_turn=35,
        charge_per_move=120,berth_charge=380,pilotage=1800,towage=2200,
        crane_eff=22.0,congestion=1.15,
        population=5000000,gdp=30.0,rail=True,road=True,
        routes=["SAF1","EUR_N1","MEA1"],max_draft=12.0))
    p.append(P("NGLOS", "Port of Lagos", "拉各斯港",
        6.45, 3.4, "AFRICA_WEST", "尼日利亚",
        [B("LG-A1","Apapa-1","CONTAINER",280,11.0,8000,3,20),
         B("LG-A2","Apapa-2","CONTAINER",280,11.0,8000,3,20),
         B("LG-A3","Apapa-3","CONTAINER",280,11.0,8000,3,20),
         B("LG-TC1","Tin Can-1","CONTAINER",300,11.5,8000,3,20),
         B("LG-TC2","Tin Can-2","CONTAINER",300,11.5,8000,3,20)],
        yard_capacity=300000,dwell=80,truck_turn=45,
        charge_per_move=115,berth_charge=350,pilotage=1800,towage=2200,
        crane_eff=20.0,congestion=1.3,
        population=15000000,gdp=60.0,rail=False,road=True,
        routes=["SAF1","EUR_N1","MEA1"],max_draft=11.5))
    return p


if __name__ == "__main__":
    main()
