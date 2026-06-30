"""仿真控制 API"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from ...config import settings
from .. import app as app_mod
from ...simulation.engine import SimulationEngine, SimulationConfig
from ...simulation.processes.bunker_management import BunkerManager
from ..websocket import ws_manager

router = APIRouter()


class SimulationConfigRequest(BaseModel):
    duration_days: float = 365.0
    initial_speed: float = 1.0


class SpeedRequest(BaseModel):
    speed: float = 1.0


def _get_engine() -> Optional[SimulationEngine]:
    """获取当前仿真引擎实例"""
    return app_mod.simulation_engine


@router.get("/state")
async def get_simulation_state():
    """获取仿真状态"""
    engine = _get_engine()
    if engine is None:
        return {"status": "not_initialized"}
    return engine.get_state()


@router.post("/start")
async def start_simulation(config: Optional[SimulationConfigRequest] = None):
    """启动仿真"""
    engine = _get_engine()
    if engine and engine.status.value == "running":
        raise HTTPException(400, "仿真已在运行")

    sim_config = SimulationConfig(
        duration_days=config.duration_days if config else 365.0,
        initial_speed=config.initial_speed if config else 1.0,
    )
    engine = SimulationEngine(config=sim_config)

    # 加载数据
    bunker_managers = {}
    vessel_dict = app_mod.data_loader.vessels
    for imo in vessel_dict:
        bunker_managers[imo] = BunkerManager(
            initial_fuel_tons=vessel_dict[imo].fuel_consumption_at_design * 7,
            tank_capacity_tons=vessel_dict[imo].fuel_consumption_at_design * 14,
        )

    engine.load_data(
        vessels=vessel_dict,
        ports=app_mod.data_loader.ports,
        routes=app_mod.data_loader.routes,
        slot_pools=[],
        bunker_managers=bunker_managers,
        container_inventory=None,
    )

    app_mod.simulation_engine = engine
    ws_manager.register_to_event_bus()

    success = await engine.start()
    if not success:
        app_mod.simulation_engine = None
        raise HTTPException(500, "仿真启动失败")

    return engine.get_state()


@router.post("/pause")
async def pause_simulation():
    """暂停仿真"""
    engine = _get_engine()
    if engine is None:
        raise HTTPException(400, "仿真未初始化")
    await engine.pause()
    return engine.get_state()


@router.post("/resume")
async def resume_simulation():
    """恢复仿真"""
    engine = _get_engine()
    if engine is None:
        raise HTTPException(400, "仿真未初始化")
    await engine.resume()
    return engine.get_state()


@router.post("/stop")
async def stop_simulation():
    """停止仿真"""
    engine = _get_engine()
    if engine is None:
        raise HTTPException(400, "仿真未初始化")
    await engine.stop()
    return engine.get_state()


@router.post("/speed")
async def set_speed(req: SpeedRequest):
    """设置仿真速度"""
    engine = _get_engine()
    if engine is None:
        raise HTTPException(400, "仿真未初始化")
    engine.set_speed(req.speed)
    return engine.get_state()
