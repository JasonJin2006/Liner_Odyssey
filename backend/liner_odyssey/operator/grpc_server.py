"""gRPC 运算器服务端

提供基于 gRPC 协议的运算器注册、状态查询和决策提交接口。
使用 grpc.aio 实现异步 gRPC 服务。
"""

import asyncio
import logging
from concurrent import futures
from typing import Optional

try:
    import grpc
    from grpc import aio as grpc_aio
    GRPC_AVAILABLE = True
except ImportError:
    GRPC_AVAILABLE = False

from .registry import OperatorRegistry
from .protocol import (
    ProtocolMessage,
    serialize_message,
    deserialize_message,
    create_register_response,
    create_state_snapshot,
)
from ..config.settings import settings

logger = logging.getLogger(__name__)

# gRPC 服务端口
GRPC_PORT = getattr(settings, "GRPC_PORT", 50051)
MAX_WORKERS = 10


class OperatorGrpcService:
    """
    运算器 gRPC 服务

    处理运算器的注册、状态查询、决策提交等 RPC 请求。
    当 grpcio 未安装时，提供纯 Python 回退实现。
    """

    def __init__(self, registry: OperatorRegistry):
        self.registry = registry
        self._server: Optional[grpc_aio.Server] = None
        self._running = False

    async def start(self, host: str = "0.0.0.0", port: int = GRPC_PORT):
        """启动 gRPC 服务"""
        if not GRPC_AVAILABLE:
            logger.warning(
                "grpcio 未安装，gRPC 服务不可用。"
                "请运行: pip install grpcio grpcio-tools"
            )
            return

        self._server = grpc_aio.server(
            futures.ThreadPoolExecutor(max_workers=MAX_WORKERS)
        )

        # TODO: 注册 proto 生成的服务类
        # from proto.generated import operator_pb2_grpc
        # operator_pb2_grpc.add_OperatorServiceServicer_to_server(
        #     OperatorServiceServicer(self.registry), self._server
        # )

        listen_addr = f"{host}:{port}"
        self._server.add_insecure_port(listen_addr)
        await self._server.start()
        self._running = True
        logger.info(f"gRPC 运算器服务已启动: {listen_addr}")

    async def stop(self):
        """停止 gRPC 服务"""
        if self._server:
            await self._server.stop(grace=5)
            self._running = False
            logger.info("gRPC 运算器服务已停止")

    @property
    def is_running(self) -> bool:
        return self._running


# ============================================================
# HTTP 回退端点（当 gRPC 不可用时）
# ============================================================

class OperatorHTTPHandler:
    """
    运算器 HTTP 回退处理器

    当 gRPC 不可用时，通过 HTTP REST 端点提供运算器通信。
    """

    def __init__(self, registry: OperatorRegistry):
        self.registry = registry

    async def handle_register(self, message: dict) -> dict:
        """处理注册请求"""
        name = message.get("name", "")
        operator_type = message.get("operator_type", "")
        version = message.get("version", "1.0.0")
        endpoint = message.get("endpoint", "")

        from .base import BaseOperator, OperatorInfo

        class DynamicOperator(BaseOperator):
            async def initialize(self) -> bool:
                return True

            async def on_simulation_event(self, event: dict):
                return None

            async def on_state_update(self, state: dict):
                pass

        info = OperatorInfo(
            name=name,
            version=version,
            operator_type=operator_type,
            endpoint=endpoint,
        )
        operator = DynamicOperator(info)
        success = await self.registry.register(operator)

        return {
            "success": success,
            "operator_id": name,
            "message": f"运算器 {name} 注册{'成功' if success else '失败'}",
        }

    async def handle_event(self, event: dict) -> list[dict]:
        """向所有运算器广播事件并收集决策"""
        decisions = await self.registry.broadcast_event(event)
        return [d.__dict__ for d in decisions]

    async def handle_state_query(self) -> dict:
        """处理状态查询"""
        return {
            "operator_count": self.registry.count,
            "operators": self.registry.list_operators(),
        }
