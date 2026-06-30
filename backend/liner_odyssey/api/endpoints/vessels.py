"""船舶数据 API（DataLoader）"""

from fastapi import APIRouter, HTTPException
from typing import Optional

from .. import app as app_mod

router = APIRouter()


@router.get("")
async def list_vessels():
    """获取所有船舶"""
    vessels = [v.to_dict() for v in app_mod.data_loader.vessels.values()]
    return {"vessels": vessels, "total": len(vessels)}


@router.get("/{imo}")
async def get_vessel(imo: str):
    """获取船舶详情"""
    vessel = app_mod.data_loader.get_vessel(imo)
    if vessel is None:
        raise HTTPException(404, f"未找到船舶 {imo}")
    return vessel.to_dict()
