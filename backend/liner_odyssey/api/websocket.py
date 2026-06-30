"""WebSocket 实时事件推送"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import asyncio
import json
import logging
from typing import Set

from ..simulation.events import SimulationEvent
from . import app as app_mod

logger = logging.getLogger(__name__)

router = APIRouter()


class WebSocketManager:
    """
    WebSocket 连接管理器

    作为 EventBus 的外部监听器，将仿真事件广播到所有已连接的 WS 客户端。
    """

    def __init__(self):
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self._connections.add(ws)
        logger.info(f"WebSocket 客户端连接，当前连接数: {len(self._connections)}")

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            self._connections.discard(ws)
        logger.info(f"WebSocket 客户端断开，剩余连接: {len(self._connections)}")

    def register_to_event_bus(self):
        """将本管理器注册为 EventBus 的外部监听器"""
        engine = app_mod.simulation_engine
        if engine and engine.event_bus:
            engine.event_bus.add_external_listener(self.broadcast_event)
            logger.info("WebSocket 管理器已注册到事件总线")

    async def broadcast_event(self, event: SimulationEvent):
        """EventBus 外部监听器回调——广播事件到所有 WS 客户端"""
        payload = json.dumps(event.to_frontend_dict(), ensure_ascii=False, default=str)
        async with self._lock:
            disconnected = set()
            for ws in self._connections:
                try:
                    await ws.send_text(payload)
                except Exception:
                    disconnected.add(ws)
            for ws in disconnected:
                self._connections.discard(ws)


# 全局单例
ws_manager = WebSocketManager()


@router.websocket("/ws")
async def simulation_websocket(websocket: WebSocket):
    """WebSocket 端点: 实时推送仿真事件"""
    await ws_manager.connect(websocket)

    # 如果引擎还未注册到 EventBus，立即注册
    engine = app_mod.simulation_engine
    if engine and engine.event_bus:
        # 检查是否已注册（简单检查）
        if ws_manager.broadcast_event not in engine.event_bus._external_listeners:
            ws_manager.register_to_event_bus()

    try:
        # 保持连接——接收客户端消息（用于 pong/keepalive）
        while True:
            data = await websocket.receive_text()
            # 可处理客户端命令（如 ping/pong）
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning(f"WebSocket 异常: {e}")
    finally:
        await ws_manager.disconnect(websocket)
