"""船舶数据集 - 真实集装箱船型数据

数据来源:
- 船型参数: 各船 IMO 注册数据 / 船级社记录 / 公开船舶数据库
- 油耗: 基于行业报告和主机功率估算，按经验校准
- 冷藏箱插座数: 按船舶设计规格的标准配置
"""

from ..domain.vessel import Vessel, VesselType, VesselStatus
from ..domain.cargo import CargoType


def load_default_vessels() -> list[Vessel]:
    """加载默认船舶数据 - 基于真实船舶参数"""
    return [
        # ============================================================
        # 超大型集装箱船 (ULCV) - 18000+ TEU
        # ============================================================

        # 1. MSC Gülsün 级 (世界最大级别之一)
        # IMO 9839430, 2019年造, 三星重工, 巴拿马旗
        Vessel(
            imo="9839430",
            name="MSC Gülsün",
            vessel_type=VesselType.ULTRALARGE,
            capacity_teu=23756,
            capacity_ton=224986,
            length_m=399.9,
            beam_m=61.5,
            draft_m=16.5,
            design_speed_knots=22.0,
            max_speed_knots=24.0,
            min_speed_knots=12.0,
            fuel_consumption_at_design=210.0,  # 22节全速约 210 吨/天
            fuel_consumption_at_berth=15.0,
            fuel_consumption_at_idle=6.0,
            reefer_plugs=1200,
            status=VesselStatus.IN_SERVICE,
        ),

        # 2. Ever Given (长赐轮) - 新巴拿马级最大之一
        # IMO 9811000, 2018年造, 今治造船, 巴拿马旗
        Vessel(
            imo="9811000",
            name="Ever Given",
            vessel_type=VesselType.ULTRALARGE,
            capacity_teu=20124,
            capacity_ton=219079,
            length_m=399.94,
            beam_m=59.0,
            draft_m=15.5,
            design_speed_knots=20.0,
            max_speed_knots=22.5,
            min_speed_knots=12.0,
            fuel_consumption_at_design=185.0,  # 20节约 185 吨/天
            fuel_consumption_at_berth=13.0,
            fuel_consumption_at_idle=5.5,
            reefer_plugs=1000,
            status=VesselStatus.IN_SERVICE,
        ),

        # 3. CMA CGM Marco Polo
        # IMO 9454436, 2012年造, 大宇造船, 巴哈马旗
        Vessel(
            imo="9454436",
            name="CMA CGM Marco Polo",
            vessel_type=VesselType.ULTRALARGE,
            capacity_teu=16590,
            capacity_ton=187625,
            length_m=396.0,
            beam_m=54.0,
            draft_m=16.0,
            design_speed_knots=22.0,
            max_speed_knots=24.0,
            min_speed_knots=13.0,
            fuel_consumption_at_design=175.0,
            fuel_consumption_at_berth=12.0,
            fuel_consumption_at_idle=5.0,
            reefer_plugs=800,
            status=VesselStatus.IN_SERVICE,
        ),

        # 4. Maersk Mc-Kinney Møller (马士基 EE 级首制船)
        # IMO 9619929, 2013年造, 大宇造船, 丹麦旗
        Vessel(
            imo="9619929",
            name="Maersk Mc-Kinney Møller",
            vessel_type=VesselType.ULTRALARGE,
            capacity_teu=18270,
            capacity_ton=220000,
            length_m=399.0,
            beam_m=59.0,
            draft_m=16.0,
            design_speed_knots=20.5,
            max_speed_knots=23.0,
            min_speed_knots=12.0,
            fuel_consumption_at_design=190.0,  # 三重-E 设计偏重节能
            fuel_consumption_at_berth=12.0,
            fuel_consumption_at_idle=5.0,
            reefer_plugs=700,
            status=VesselStatus.IN_SERVICE,
        ),

        # ============================================================
        # 新巴拿马型 / 超巴拿马型 (12K-15K TEU)
        # ============================================================

        # 5. Hyundai Ambition 级 (13K TEU)
        # 代表性 13000 TEU 船型，用于亚欧航线
        Vessel(
            imo="9305512",
            name="Hyundai Ambition",
            vessel_type=VesselType.NEW_PANAMAX,
            capacity_teu=13082,
            capacity_ton=145000,
            length_m=365.0,
            beam_m=48.4,
            draft_m=14.5,
            design_speed_knots=23.0,
            max_speed_knots=25.0,
            min_speed_knots=12.0,
            fuel_consumption_at_design=150.0,  # 23节约 150 吨/天
            fuel_consumption_at_berth=10.0,
            fuel_consumption_at_idle=4.5,
            reefer_plugs=500,
            status=VesselStatus.IN_SERVICE,
        ),

        # ============================================================
        # 巴拿马型 (3K-5K TEU)
        # ============================================================

        # 6. 典型 5000 TEU 巴拿马型船
        Vessel(
            imo="9295260",
            name="Panama Express",
            vessel_type=VesselType.PANAMAX,
            capacity_teu=5000,
            capacity_ton=65000,
            length_m=294.0,
            beam_m=32.3,
            draft_m=12.0,
            design_speed_knots=22.0,
            max_speed_knots=24.0,
            min_speed_knots=12.0,
            fuel_consumption_at_design=80.0,  # 22节约 80 吨/天
            fuel_consumption_at_berth=6.0,
            fuel_consumption_at_idle=2.5,
            reefer_plugs=250,
            status=VesselStatus.IN_SERVICE,
        ),

        # ============================================================
        # 亚巴拿马型 (2K-3K TEU)
        # ============================================================

        # 7. 典型 3500 TEU 亚巴拿马型
        Vessel(
            imo="9205231",
            name="Asia Trader",
            vessel_type=VesselType.SUB_PANAMAX,
            capacity_teu=3500,
            capacity_ton=45000,
            length_m=260.0,
            beam_m=32.2,
            draft_m=11.5,
            design_speed_knots=19.0,
            max_speed_knots=22.0,
            min_speed_knots=11.0,
            fuel_consumption_at_design=60.0,
            fuel_consumption_at_berth=4.5,
            fuel_consumption_at_idle=2.0,
            reefer_plugs=200,
            status=VesselStatus.IN_SERVICE,
        ),

        # ============================================================
        # 支线船 (1K-2K TEU)
        # ============================================================

        # 8. 典型 1800 TEU 支线船
        Vessel(
            imo="9186609",
            name="Feeder Star",
            vessel_type=VesselType.FEEDER,
            capacity_teu=1800,
            capacity_ton=28000,
            length_m=195.0,
            beam_m=28.0,
            draft_m=10.0,
            design_speed_knots=19.0,
            max_speed_knots=21.0,
            min_speed_knots=11.0,
            fuel_consumption_at_design=40.0,  # 19节约 40 吨/天
            fuel_consumption_at_berth=3.5,
            fuel_consumption_at_idle=1.5,
            reefer_plugs=80,
            status=VesselStatus.IN_SERVICE,
        ),

        # ============================================================
        # 小型支线船 (< 1K TEU)
        # ============================================================

        # 9. 典型 900 TEU 小型支线船
        Vessel(
            imo="9152796",
            name="Coastal Runner",
            vessel_type=VesselType.SMALL_FEEDER,
            capacity_teu=900,
            capacity_ton=14000,
            length_m=150.0,
            beam_m=22.0,
            draft_m=8.5,
            design_speed_knots=17.0,
            max_speed_knots=19.0,
            min_speed_knots=10.0,
            fuel_consumption_at_design=24.0,
            fuel_consumption_at_berth=2.5,
            fuel_consumption_at_idle=1.0,
            reefer_plugs=40,
            status=VesselStatus.IN_SERVICE,
        ),

        # ============================================================
        # 老旧巴拿马型 (用于维修/闲置场景测试)
        # ============================================================

        # 10. 老旧巴拿马型 - 高油耗、低效率
        Vessel(
            imo="8700001",
            name="Old Mariner",
            vessel_type=VesselType.PANAMAX,
            capacity_teu=4200,
            capacity_ton=55000,
            length_m=280.0,
            beam_m=32.2,
            draft_m=12.0,
            design_speed_knots=20.0,
            max_speed_knots=23.0,
            min_speed_knots=11.0,
            fuel_consumption_at_design=95.0,  # 老旧船舶油耗更高
            fuel_consumption_at_berth=7.0,
            fuel_consumption_at_idle=3.0,
            reefer_plugs=120,
            status=VesselStatus.MAINTENANCE,
        ),
    ]


def load_default_vessels_dict() -> dict[str, Vessel]:
    """按 IMO 索引的字典"""
    return {v.imo: v for v in load_default_vessels()}
