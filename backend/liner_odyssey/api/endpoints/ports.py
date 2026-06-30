"""港口数据 API"""
from fastapi import APIRouter, HTTPException
from .. import app as app_mod

router = APIRouter()


def _get_loader():
    return app_mod.data_loader


@router.get("")
async def list_ports():
    """获取所有港口列表（轻量级，仅基本信息）"""
    loader = _get_loader()
    ports = list(loader.ports.values())
    return {
        "ports": [
            {
                "port_id": p.code,
                "code": p.code,
                "name": p.name,
                "name_cn": p.name_cn,
                "region": p.region.value,
                "country": p.country,
                "latitude": p.latitude,
                "longitude": p.longitude,
                "total_berths": p.total_berths,
                "yard_capacity_teu": p.yard_capacity_teu,
                "congestion_factor": p.congestion_factor,
                "dwell_time_hours": p.dwell_time_hours,
            }
            for p in ports
        ],
        "total": len(ports),
    }


@router.get("/{port_code}")
async def get_port_detail(port_code: str):
    """获取单个港口详细信息"""
    loader = _get_loader()
    port = loader.get_port(port_code.upper())
    if port is None:
        raise HTTPException(404, f"未找到港口 {port_code}")
    return port.to_dict()
