"""仿真事件 API"""
from fastapi import APIRouter, Query
from typing import Optional
from .. import app as app_mod

router = APIRouter()


def _get_engine():
    return app_mod.simulation_engine


@router.get("/events")
async def get_simulation_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    since_id: Optional[str] = None,
):
    """获取仿真事件历史"""
    engine = _get_engine()
    if engine is None:
        return {"events": [], "total": 0, "page": page, "page_size": page_size}

    history = engine.event_bus.get_history(limit=engine.config.event_bus_max_size)
    if since_id:
        for index, ev in enumerate(history):
            if ev.to_frontend_dict()["id"] == since_id:
                history = history[index + 1:]
                break

    total = len(history)
    start = (page - 1) * page_size
    batch = history[start: start + page_size]

    events = [ev.to_frontend_dict() for ev in batch]

    return {"events": events, "total": total, "page": page, "page_size": page_size}
