"""船舶数据 API（DataLoader）"""

from fastapi import APIRouter, HTTPException
from typing import Optional

from .. import app as app_mod

router = APIRouter()


@router.get("")
async def list_vessels():
    """获取所有船舶"""
    mode = app_mod.world_mode if app_mod.world_mode in {"simulation", "live_ais"} else "simulation"
    app_mod.world_mode = mode
    stream_ready = bool(
        app_mod.aisstream_service
        and app_mod.aisstream_service.enabled
        and app_mod.aisstream_service.positions
    )
    ais_ready = bool(
        app_mod.data_loader.ais_overlay
        and app_mod.data_loader.ais_overlay.ready
        and app_mod.data_loader.ais_overlay.matched > 0
    )
    source = "simulation"
    vessels = [v.to_dict() for v in app_mod.data_loader.vessels.values()]
    if mode == "live_ais" and ais_ready:
        source = "ais"
        vessels = [v.to_dict() for v in app_mod.data_loader.ais_vessels.values()]
    if mode == "live_ais" and stream_ready:
        source = "aisstream"
        vessels = app_mod.aisstream_service.vessel_dicts()

    return {
        "vessels": vessels,
        "total": len(vessels),
        "world_mode": mode,
        "position_source": source,
        "ais_ready": ais_ready or stream_ready,
        "aisstream": app_mod.aisstream_service.status() if app_mod.aisstream_service else None,
    }


@router.get("/{imo}")
async def get_vessel(imo: str):
    """获取船舶详情"""
    vessel = app_mod.data_loader.get_vessel(imo)
    if vessel is None:
        raise HTTPException(404, f"未找到船舶 {imo}")
    return vessel.to_dict()
