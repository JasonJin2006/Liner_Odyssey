"""仿真-运算器交互协议实现

定义运算器与仿真核心之间的消息格式和交互流程。
"""

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Optional


# ============================================================
# 协议消息定义
# ============================================================

@dataclass
class ProtocolMessage:
    """协议消息基类"""
    type: str                       # 消息类型
    version: str = "1.0"            # 协议版本
    timestamp: float = field(default_factory=lambda: datetime.now().timestamp())
    message_id: str = ""
    sender: str = ""
    payload: dict = field(default_factory=dict)


# 消息类型常量
class MessageType:
    # 注册
    REGISTER_REQUEST = "register_request"
    REGISTER_RESPONSE = "register_response"
    UNREGISTER_REQUEST = "unregister_request"
    UNREGISTER_RESPONSE = "unregister_response"

    # 仿真状态
    STATE_SNAPSHOT = "state_snapshot"
    STATE_QUERY = "state_query"
    STATE_RESPONSE = "state_response"

    # 事件
    EVENT_NOTIFICATION = "event_notification"
    EVENT_SUBSCRIBE = "event_subscribe"
    EVENT_UNSUBSCRIBE = "event_unsubscribe"

    # 决策
    DECISION_SUBMIT = "decision_submit"
    DECISION_ACK = "decision_ack"

    # 心跳
    HEARTBEAT = "heartbeat"
    HEARTBEAT_ACK = "heartbeat_ack"

    # 错误
    ERROR = "error"


def create_register_request(name: str, operator_type: str, version: str,
                            endpoint: str = "", capabilities: list[str] = None) -> ProtocolMessage:
    """创建运算器注册请求"""
    return ProtocolMessage(
        type=MessageType.REGISTER_REQUEST,
        payload={
            "name": name,
            "operator_type": operator_type,
            "version": version,
            "endpoint": endpoint,
            "capabilities": capabilities or [],
        },
    )


def create_register_response(success: bool, operator_id: str = "",
                             message: str = "") -> ProtocolMessage:
    """创建注册响应"""
    return ProtocolMessage(
        type=MessageType.REGISTER_RESPONSE,
        payload={
            "success": success,
            "operator_id": operator_id,
            "message": message,
        },
    )


def create_state_snapshot(sim_time: float, status: str,
                          vessels: list[dict] = None,
                          ports: list[dict] = None,
                          metrics: dict = None) -> ProtocolMessage:
    """创建仿真状态快照消息"""
    return ProtocolMessage(
        type=MessageType.STATE_SNAPSHOT,
        payload={
            "sim_time": sim_time,
            "status": status,
            "vessels": vessels or [],
            "ports": ports or [],
            "metrics": metrics or {},
        },
    )


def create_event_notification(event_type: str, event_data: dict) -> ProtocolMessage:
    """创建事件通知消息"""
    return ProtocolMessage(
        type=MessageType.EVENT_NOTIFICATION,
        payload={
            "event_type": event_type,
            "event_data": event_data,
        },
    )


def create_decision_submit(operator_name: str, decision_type: str,
                           target_id: str, value: Any,
                           confidence: float = 1.0,
                           metadata: dict = None) -> ProtocolMessage:
    """创建决策提交消息"""
    return ProtocolMessage(
        type=MessageType.DECISION_SUBMIT,
        payload={
            "operator_name": operator_name,
            "decision_type": decision_type,
            "target_id": target_id,
            "value": value,
            "confidence": confidence,
            "metadata": metadata or {},
        },
    )


def create_heartbeat(operator_name: str) -> ProtocolMessage:
    """创建心跳消息"""
    return ProtocolMessage(
        type=MessageType.HEARTBEAT,
        payload={
            "operator_name": operator_name,
        },
    )


# ============================================================
# 序列化/反序列化
# ============================================================

def serialize_message(msg: ProtocolMessage) -> bytes:
    """序列化协议消息为 JSON bytes"""
    return json.dumps(asdict(msg)).encode("utf-8")


def deserialize_message(data: bytes) -> ProtocolMessage:
    """从 JSON bytes 反序列化协议消息"""
    raw = json.loads(data.decode("utf-8"))
    return ProtocolMessage(
        type=raw.get("type", ""),
        version=raw.get("version", "1.0"),
        timestamp=raw.get("timestamp", 0.0),
        message_id=raw.get("message_id", ""),
        sender=raw.get("sender", ""),
        payload=raw.get("payload", {}),
    )


# ============================================================
# 错误码
# ============================================================

class ProtocolError(Exception):
    """协议错误"""
    pass


class ErrorCode:
    UNKNOWN = "UNKNOWN"
    INVALID_MESSAGE = "INVALID_MESSAGE"
    REGISTRATION_FAILED = "REGISTRATION_FAILED"
    OPERATOR_NOT_FOUND = "OPERATOR_NOT_FOUND"
    DECISION_REJECTED = "DECISION_REJECTED"
    TIMEOUT = "TIMEOUT"
