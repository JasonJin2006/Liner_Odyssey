"""
生成完整的 ports.py 数据文件
运行方式: cd backend && python -m liner_odyssey.data.generate_ports_data
"""
import os, sys

# 确保路径正确
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from liner_odyssey.domain.port import Port, PortRegion, Berth, BerthType

def write_port_file(filepath, docstring, region_enum_value):
    """Write a port data module file"""
    lines = []
    lines.append(f'"""港口数据文件 - {docstring}"""')
    lines.append('')
    lines.append('from ...domain.port import Port, PortRegion, Berth, BerthType')
    lines.append('')
    lines.append('')
    lines.append('def load_ports() -> list[Port]:')
    lines.append('    """加载该区域港口数据"""')
    lines.append('    return [')
    return lines

def append_port(lines, p, berths, region_module):
    """Append a Port definition"""
    lines.append(f'        Port(')
    lines.append(f'            code="{p["code"]}", name="{p["name"]}", name_cn="{p["name_cn"]}",')
    lines.append(f'            region=PortRegion.{p["region"]}, country="{p["country"]}",')
    lines.append(f'            latitude={p["lat"]}, longitude={p["lon"]},')
    lines.append(f'            total_berths={p["total_berths"]}, max_draft_m={p["max_draft"]}, yard_capacity_teu={p["yard_capacity"]},')
    lines.append(f'            berths=[')
    for b in berths:
        lines.append(f'                Berth("{b[0]}", "{b[1]}", BerthType.CONTAINER, {b[2]}, {b[3]}, {b[4]}, {b[5]}, {b[6]}),')
    lines.append(f'            ],')
    lines.append(f'            avg_moves_per_hour_per_crane={p["crane_eff"]},')
    lines.append(f'            port_charge_per_move={p["charge_move"]}, berth_charge_per_hour={p["charge_berth"]},')
    lines.append(f'            pilotage_charge={p["pilotage"]}, towage_charge={p["towage"]},')
    lines.append(f'            hinterland_population={p["pop"]}, hinterland_gdp_billion={p["gdp"]},')
    lines.append(f'            rail_connectivity={str(p["rail"])}, road_connectivity={str(p["road"])},')
    lines.append(f'            congestion_factor={p["congestion"]},')
    lines.append(f'        ),')

def close_file(lines):
    lines.append('    ]')

if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__), "ports_data")
    os.makedirs(output_dir, exist_ok=True)

    # ======== 1. 东北亚 ========
    lines = write_port_file(None, "东北亚港口 - 中国、韩国、日本", "ASIA_NORTH")

    # 上海港
    append_port(lines, {
        "code": "CNSHA", "name": "Shanghai", "name_cn": "上海港",
        "region": "ASIA_NORTH", "country": "China",
        "lat": 31.2304, "lon": 121.4737,
        "total_berths": 49, "max_draft": 16.5, "yard_capacity": 6_300_000,
        "crane_eff": 32.0, "charge_move": 115.0, "charge_berth": 580.0,
        "pilotage": 3500.0, "towage": 5000.0,
        "pop": 28_000_000, "gdp": 700.0, "rail": True, "road": True,
        "congestion": 1.15,
    }, [
        ("SHA-Y01","洋山一期1#",300,16.0,24000,5,32.0),
        ("SHA-Y02","洋山一期2#",300,16.0,24000,5,32.0),
        ("SHA-Y03","洋山一期3#",300,16.0,24000,5,32.0),
        ("SHA-Y04","洋山一期4#",300,16.0,24000,5,32.0),
        ("SHA-Y05","洋山一期5#",300,16.0,24000,5,32.0),
        ("SHA-Y06","洋山二期6#",350,16.5,25000,5,32.0),
        ("SHA-Y07","洋山二期7#",350,16.5,25000,5,32.0),
        ("SHA-Y08","洋山二期8#",350,16.5,25000,5,32.0),
        ("SHA-Y09","洋山二期9#",350,16.5,25000,5,32.0),
        ("SHA-Y10","洋山三期10#",350,16.5,26000,6,33.0),
        ("SHA-Y11","洋山三期11#",350,16.5,26000,6,33.0),
        ("SHA-Y12","洋山三期12#",350,16.5,26000,6,33.0),
        ("SHA-Y13","洋山三期13#",350,16.5,26000,6,33.0),
        ("SHA-Y14","洋山三期14#",350,16.5,26000,6,33.0),
        ("SHA-Y15","洋山三期15#",350,16.5,26000,6,33.0),
        ("SHA-Y16","洋山四期16#",400,16.5,28000,7,35.0),
        ("SHA-Y17","洋山四期17#",400,16.5,28000,7,35.0),
        ("SHA-Y18","洋山四期18#",400,16.5,28000,7,35.0),
        ("SHA-Y19","洋山四期19#",400,16.5,28000,7,35.0),
        ("SHA-Y20","洋山四期20#",400,16.5,28000,7,35.0),
        ("SHA-W01","外高桥一期",300,12.0,18000,4,28.0),
        ("SHA-W02","外高桥二期",300,12.0,18000,4,28.0),
        ("SHA-W03","外高桥三期",350,13.0,20000,5,30.0),
        ("SHA-W04","外高桥四期",350,13.0,20000,5,30.0),
        ("SHA-W05","外高桥五期",350,13.0,20000,5,30.0),
    ], "ASIA_NORTH")

    close_file(lines)

    with open(os.path.join(output_dir, "asia_north.py"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"完成: {os.path.join(output_dir, 'asia_north.py')}")
    print(f"写入 {len(lines)} 行")
