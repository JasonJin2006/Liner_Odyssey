"""FastAPI 应用入口"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

from ..config import settings
from ..data.aisstream import AISStreamService, parse_json_setting
from ..data.loader import DataLoader
from ..simulation.engine import SimulationEngine, SimulationConfig

logger = logging.getLogger(__name__)

# 全局仿真引擎实例
simulation_engine: SimulationEngine = None

# 全局数据加载器
data_loader: DataLoader = None

# 全局 AISStream 实时服务
aisstream_service: AISStreamService = None

# 全局世界视图模式: simulation | live_ais
world_mode: str = "simulation"


def reset_state() -> None:
    """重置全局状态（主要用于测试）"""
    global simulation_engine, data_loader, aisstream_service, world_mode
    simulation_engine = None
    data_loader = None
    aisstream_service = None
    world_mode = "simulation"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    yield
    if aisstream_service:
        await aisstream_service.stop()


def create_app() -> FastAPI:
    """创建 FastAPI 应用"""
    global data_loader, aisstream_service
    data_loader = DataLoader()
    data_loader.load_default()
    aisstream_service = AISStreamService(
        api_key=settings.AISSTREAM_API_KEY,
        bounding_boxes=parse_json_setting(settings.AISSTREAM_BOUNDING_BOXES, [[[-90.0, -180.0], [90.0, 180.0]]]),
        message_types=parse_json_setting(settings.AISSTREAM_MESSAGE_TYPES, ["PositionReport"]),
        enabled=settings.AISSTREAM_ENABLED,
        max_positions=settings.AISSTREAM_MAX_POSITIONS,
        max_position_age_seconds=settings.AISSTREAM_MAX_POSITION_AGE_SECONDS,
    )

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册路由
    from .endpoints.simulation import router as sim_router
    from .endpoints.vessels import router as vessel_router
    from .endpoints.ports import router as port_router
    from .endpoints.routes import router as route_router
    from .endpoints.statistics import router as stats_router
    from .endpoints.operators import router as operator_router
    from .endpoints.events import router as event_router
    from .endpoints.optimization import router as optimization_router
    from .endpoints.ml import router as ml_router
    from .endpoints.data_sources import router as data_sources_router
    from .endpoints.world import router as world_router
    from .websocket import router as ws_router

    app.include_router(sim_router, prefix="/api/v1/simulation", tags=["仿真控制"])
    app.include_router(event_router, prefix="/api/v1/simulation", tags=["仿真控制"])
    app.include_router(vessel_router, prefix="/api/v1/vessels", tags=["船舶"])
    app.include_router(port_router, prefix="/api/v1/ports", tags=["港口"])
    app.include_router(route_router, prefix="/api/v1/routes", tags=["航线"])
    app.include_router(stats_router, prefix="/api/v1/statistics", tags=["统计"])
    app.include_router(operator_router, prefix="/api/v1/operators", tags=["运算器"])
    app.include_router(optimization_router, prefix="/api/v1/optimization", tags=["优化"])
    app.include_router(ml_router, prefix="/api/v1/ml", tags=["ML"])
    app.include_router(data_sources_router, prefix="/api/v1/data-sources", tags=["数据源"])
    app.include_router(world_router, prefix="/api/v1/world", tags=["世界模式"])
    app.include_router(ws_router, prefix="/api/v1")

    @app.get("/api/health")
    async def health_check():
        return {"status": "ok", "version": settings.APP_VERSION}

    return app


app = create_app()
