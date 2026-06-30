"""统计数据 API（DataLoader）"""

from fastapi import APIRouter, HTTPException

from .. import app as app_mod

router = APIRouter()


@router.get("/global")
async def get_global_metrics():
    """获取全局统计 — 基于 DataLoader 真实数据"""
    vessels = list(app_mod.data_loader.vessels.values())
    routes = list(app_mod.data_loader.routes.values())
    ports = list(app_mod.data_loader.ports.values())

    total_teu_capacity = sum(v.capacity_teu for v in vessels)
    total_revenue = sum(r.total_revenue for r in routes)
    total_cost = sum(r.total_cost for r in routes)
    total_profit = total_revenue - total_cost
    profit_margin = round((total_profit / total_revenue * 100), 1) if total_revenue > 0 else 0.0

    # 平均运价：从 trade_lanes 加载
    try:
        from ...data.trade_lanes import load_default_trade_lanes
        lanes = load_default_trade_lanes()
        avg_freight_rate = round(
            sum(l.avg_freight_rate for l in lanes) / len(lanes), 2
        ) if lanes else 0.0
    except ImportError:
        avg_freight_rate = 0.0

    return {
        "total_vessels": len(vessels),
        "total_ports": len(ports),
        "total_routes": len(routes),
        "total_teu_capacity": total_teu_capacity,
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "total_profit": total_profit,
        "profit_margin": profit_margin,
        "avg_freight_rate": avg_freight_rate,
    }


@router.get("/vessels/{vessel_imo}")
async def get_vessel_metrics(vessel_imo: str):
    """获取船舶运营统计"""
    vessel = app_mod.data_loader.get_vessel(vessel_imo)
    if vessel is None:
        raise HTTPException(404, f"未找到船舶 {vessel_imo}")

    return {
        "vessel_imo": vessel.imo,
        "name": vessel.name,
        "vessel_type": vessel.vessel_type.value,
        "capacity_teu": vessel.capacity_teu,
        "design_speed_knots": vessel.design_speed_knots,
        "total_voyages": vessel.total_voyages,
        "total_distance_nm": vessel.total_distance_nm,
        "status": vessel.status.name,
    }
