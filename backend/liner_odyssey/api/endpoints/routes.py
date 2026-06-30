"""航线数据 API（DataLoader）"""

from fastapi import APIRouter, HTTPException

from .. import app as app_mod

router = APIRouter()


@router.get("")
async def list_routes():
    """获取所有航线"""
    routes = [r.to_dict() for r in app_mod.data_loader.routes.values()]
    return {"routes": routes, "total": len(routes)}


@router.get("/{route_id}")
async def get_route(route_id: str):
    """获取航线详情"""
    route = app_mod.data_loader.get_route(route_id)
    if route is None:
        raise HTTPException(404, f"未找到航线 {route_id}")
    return route.to_dict()
