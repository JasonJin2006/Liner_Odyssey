"""AIS 数据解析模块

用于解析和处理 AIS（船舶自动识别系统）数据，
从原始 NMEA 格式数据中提取船舶动态和静态信息。
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class AISPositionReport:
    """AIS 位置报告 (Message Type 1, 2, 3)"""
    mmsi: str                   # 海上移动通信业务标识
    latitude: float
    longitude: float
    speed_over_ground: float    # 对地速度 (节)
    course_over_ground: float   # 对地航向 (度)
    true_heading: float         # 船首向 (度)
    timestamp: datetime         # 时间戳
    navigational_status: int    # 航行状态


@dataclass
class AISVesselStatic:
    """AIS 静态数据 (Message Type 5)"""
    mmsi: str
    imo: str                    # IMO 编号
    name: str                   # 船名
    vessel_type: int            # 船舶类型代码
    length_m: float
    beam_m: float
    draft_m: float
    destination: str            # 目的港


# 简单的 NMEA 句子解析模式
# 格式: !AIVDM,1,1,,A,<payload>,0*<checksum>
NMEA_PATTERN = re.compile(r"!AIVDM,[12],\d,,\w,(?P<payload>[A-Za-z0-9]+),0\*[0-9A-Fa-f]{2}")


def parse_nmea_sentence(sentence: str) -> Optional[str]:
    """
    解析 NMEA 句子，提取 payload

    Args:
        sentence: NMEA 格式数据行

    Returns:
        payload 字符串，或 None 如果格式不匹配
    """
    match = NMEA_PATTERN.match(sentence.strip())
    return match.group("payload") if match else None


def parse_ais_payload(payload: str, sentence_type: int = 1) -> Optional[dict]:
    """
    解析 AIS payload (6-bit ASCII) 为字典

    Args:
        payload: AIS 6-bit ASCII 编码的 payload
        sentence_type: 1=位置报告, 5=静态数据

    Returns:
        解析后的数据字典
    """
    # TODO: 实现完整的 6-bit ASCII 解码和 AIS 协议解析
    # AIS 解析需要参考 ITU-R M.1371 标准
    # 建议集成 libais 或 pyais 等成熟库

    _ = payload  # 占位

    if sentence_type == 1:
        return {
            "type": "position",
            "mmsi": None,
            "latitude": 0.0,
            "longitude": 0.0,
        }
    elif sentence_type == 5:
        return {
            "type": "static",
            "mmsi": None,
            "imo": None,
            "name": None,
        }
    return None


def ais_to_position_report(data: dict) -> Optional[AISPositionReport]:
    """将解析后的 AIS 数据转换为位置报告"""
    if data is None or data.get("type") != "position":
        return None
    return AISPositionReport(
        mmsi=data.get("mmsi", ""),
        latitude=data.get("latitude", 0.0),
        longitude=data.get("longitude", 0.0),
        speed_over_ground=data.get("sog", 0.0),
        course_over_ground=data.get("cog", 0.0),
        true_heading=data.get("heading", 0.0),
        timestamp=datetime.now(),
        navigational_status=data.get("status", 0),
    )
