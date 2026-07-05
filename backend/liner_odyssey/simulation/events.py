"""仿真事件定义"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Any, Optional
import asyncio
import logging

logger = logging.getLogger(__name__)


class EventType(Enum):
    """仿真事件类型"""
    # 生命周期
    SIM_START = auto()
    SIM_STOP = auto()
    SIM_PAUSE = auto()
    SIM_RESUME = auto()
    SIM_TICK = auto()       # 连续模拟节拍

    # 船舶事件
    VESSEL_DEPART = auto()      # 船舶离港
    VESSEL_ARRIVE = auto()      # 船舶到港
    VESSEL_AT_SEA = auto()      # 船舶在航（位置更新）
    VESSEL_SPEED_CHANGE = auto()
    VESSEL_BUNKER = auto()      # 加油
    BUNKER_REFUEL = auto()      # 加油操作
    BUNKER_ALERT = auto()       # 低油量告警

    # 港口事件
    PORT_BERTH_ALLOCATED = auto()
    PORT_BERTH_RELEASED = auto()
    PORT_CARGO_LOADING = auto()     # 开始装货
    PORT_CARGO_DISCHARGING = auto() # 开始卸货
    PORT_CARGO_COMPLETE = auto()    # 装卸完成
    PORT_CONGESTION_CHANGE = auto()

    # 货物事件
    BOOKING_CONFIRMED = auto()
    BOOKING_CANCELLED = auto()
    BOOKING_ROLLED = auto()
    CARGO_LOADED = auto()
    CARGO_DISCHARGED = auto()

    # 舱位事件
    SLOT_RELEASED = auto()
    SLOT_BOOKED = auto()
    SLOT_OVERBOOKING = auto()
    SLOT_RELEASE = auto()        # 舱位释放（预订周期开始）
    SLOT_BOOK = auto()           # 舱位预订
    SLOT_OVERBOOK = auto()       # 超售
    SLOT_CLOSE = auto()          # 预订关闭

    # 运营事件
    SCHEDULE_DEVIATION = auto()    # 班期偏离
    DISRUPTION = auto()            # 突发事件
    DISRUPTION_START = auto()      # 突发事件开始
    DISRUPTION_END = auto()        # 突发事件结束
    CONTAINER_REPO = auto()        # 空箱调运

    # 运算器事件
    OPERATOR_REGISTERED = auto()
    OPERATOR_DECISION = auto()
    OPERATOR_DISCONNECTED = auto()


@dataclass
class SimulationEvent:
    """仿真事件"""
    type: EventType
    timestamp: float                    # 仿真时间 (小时)
    real_timestamp: datetime = field(default_factory=datetime.now)
    source: str = ""                    # 事件来源
    data: dict = field(default_factory=dict)
    priority: int = 0                   # 优先级（越小越高）

    def to_dict(self) -> dict:
        """基础序列化"""
        return {
            "type": self.type.name,
            "sim_time_hours": round(self.timestamp, 2),
            "sim_time_days": round(self.timestamp / 24, 2),
            "real_time": self.real_timestamp.isoformat(),
            "source": self.source,
            "data": self.data,
        }

    def to_frontend_dict(self) -> dict:
        """前端友好序列化（包含 id/message/severity/关联实体等字段）"""
        return {
            "id": f"{self.real_timestamp.timestamp()}-{self.type.name}",
            "type": self.type.name,
            "message": _format_event_message(self),
            "severity": _event_severity(self),
            "time": self.real_timestamp.isoformat(),
            "sim_time_hours": round(self.timestamp, 2),
            "sim_time_days": round(self.timestamp / 24, 2),
            "source": self.source,
            "vessel_id": self.data.get("vessel_id") or self.data.get("vessel_imo") or self.data.get("imo"),
            "port_id": self.data.get("port_id") or self.data.get("port_code"),
            "data": self.data,
        }


class EventBus:
    """
    事件总线

    负责仿真内部事件分发 + 对外广播。
    支持同步（内部进程间）和异步（WebSocket/gRPC 广播）两种模式。
    """

    def __init__(self, max_size: int = 1000):
        self._subscribers: dict[EventType, list] = {}
        self._history: list[SimulationEvent] = []
        self._max_size = max_size
        self._external_listeners: list = []  # 外部监听器（WebSocket、gRPC）
        self._lock = asyncio.Lock()
        import threading
        self._thread_lock = threading.Lock()

    def subscribe(self, event_type: EventType, callback) -> None:
        """订阅事件"""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(callback)

    def unsubscribe(self, event_type: EventType, callback) -> None:
        """取消订阅"""
        if event_type in self._subscribers:
            self._subscribers[event_type] = [c for c in self._subscribers[event_type]
                                              if c is not callback]

    def add_external_listener(self, listener) -> None:
        """添加外部监听器（如 WebSocket 发送器）"""
        if listener not in self._external_listeners:
            self._external_listeners.append(listener)

    # ---- 同步版本（供 SimPy 生成器调用） ----

    def _emit_to_history(self, event: SimulationEvent) -> None:
        """公共：写入事件历史"""
        self._history.append(event)
        if len(self._history) > self._max_size:
            self._history.pop(0)

    def emit_sync(self, event: SimulationEvent) -> None:
        """
        同步发出事件（供 SimPy 进程使用）

        同步通知内部订阅者；外部监听器仅在回调为同步时一并执行。
        异步外部监听器会在 emit() 异步版本中处理。

        线程安全：使用 threading.Lock 保护共享历史。
        """
        with self._thread_lock:
            self._emit_to_history(event)

        # 同步通知内部订阅者（只执行同步回调）
        if event.type in self._subscribers:
            for callback in self._subscribers[event.type]:
                if asyncio.iscoroutinefunction(callback):
                    logger.warning(
                        "SimPy 进程中跳过异步回调 %s: 事件 %s",
                        getattr(callback, "__name__", "?"),
                        event.type,
                    )
                    continue
                try:
                    callback(event)
                except Exception as e:
                    logger.error(f"[sync] 事件处理失败 {event.type}: {e}", exc_info=True)

        # 同步通知外部监听器
        for listener in self._external_listeners:
            if asyncio.iscoroutinefunction(listener):
                continue
            try:
                listener(event)
            except Exception as e:
                logger.error(f"[sync] 外部监听器失败: {e}", exc_info=True)

    # ---- 异步版本（供 API / 外部组件调用） ----

    async def emit(self, event: SimulationEvent) -> None:
        """
        异步发出事件

        同时通知内部订阅者（同步/异步）和外部监听器（同步/异步）。
        """
        self._emit_to_history(event)

        # 通知内部订阅者
        if event.type in self._subscribers:
            for callback in self._subscribers[event.type]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(event)
                    else:
                        callback(event)
                except Exception as e:
                    logger.error(f"事件处理失败 {event.type}: {e}", exc_info=True)

        # 通知外部监听器
        for listener in self._external_listeners:
            try:
                if asyncio.iscoroutinefunction(listener):
                    await listener(event)
                else:
                    listener(event)
            except Exception as e:
                logger.error(f"外部监听器处理失败: {e}", exc_info=True)

    def get_history(self, event_type: Optional[EventType] = None,
                    limit: int = 100) -> list[SimulationEvent]:
        """获取事件历史"""
        if event_type:
            filtered = [e for e in self._history if e.type == event_type]
        else:
            filtered = self._history
        return filtered[-limit:]

    def clear(self):
        """清空事件历史"""
        self._history.clear()


def _format_event_message(ev: SimulationEvent) -> str:
    """根据事件类型生成可读消息"""
    type_map = {
        "SIM_START": "仿真启动",
        "SIM_STOP": "仿真停止",
        "SIM_PAUSE": "仿真暂停",
        "SIM_RESUME": "仿真恢复",
        "SIM_TICK": f"仿真运行中 (第 {round(ev.timestamp / 24, 1)} 天)",
        "VESSEL_DEPART": f"船舶 {ev.data.get('vessel_name', '?')} 离港",
        "VESSEL_ARRIVE": f"船舶 {ev.data.get('vessel_name', '?')} 抵达 {ev.data.get('port_name', '?')}",
        "VESSEL_AT_SEA": f"船舶 {ev.data.get('vessel_name', '?')} 航行中",
        "VESSEL_SPEED_CHANGE": f"船舶 {ev.data.get('vessel_name', '?')} 航速变更为 {ev.data.get('speed', '?')} kn",
        "VESSEL_BUNKER": f"船舶 {ev.data.get('vessel_name', '?')} 加油 {ev.data.get('amount', '?')} 吨",
        "BUNKER_REFUEL": f"船舶 {ev.data.get('vessel_name', '?')} 加油操作完成",
        "BUNKER_ALERT": f"船舶 {ev.data.get('vessel_name', '?')} 油量告警: {ev.data.get('level', '?')}%",
        "PORT_BERTH_ALLOCATED": f"泊位分配: {ev.data.get('port_name', '?')}",
        "PORT_BERTH_RELEASED": f"泊位释放: {ev.data.get('port_name', '?')}",
        "PORT_CARGO_LOADING": f"开始装货: {ev.data.get('port_name', '?')}",
        "PORT_CARGO_DISCHARGING": f"开始卸货: {ev.data.get('port_name', '?')}",
        "PORT_CARGO_COMPLETE": f"装卸完成: {ev.data.get('port_name', '?')}",
        "PORT_CONGESTION_CHANGE": f"港口 {ev.data.get('port_name', '?')} 拥堵变化: {ev.data.get('congestion', '?')}",
        "BOOKING_CONFIRMED": "订舱确认",
        "BOOKING_CANCELLED": "订舱取消",
        "BOOKING_ROLLED": "订舱延后",
        "CARGO_LOADED": "货物装船",
        "CARGO_DISCHARGED": "货物卸船",
        "SLOT_RELEASE": "舱位释放",
        "SLOT_BOOK": "舱位预订",
        "SLOT_OVERBOOK": "舱位超售",
        "SLOT_CLOSE": "舱位关闭",
        "SCHEDULE_DEVIATION": f"班期偏离: {ev.data.get('deviation_hours', '?')}h",
        "DISRUPTION": "突发事件",
        "DISRUPTION_START": "突发事件开始",
        "DISRUPTION_END": "突发事件结束",
        "CONTAINER_REPO": "空箱调运",
        "OPERATOR_REGISTERED": "运算器注册",
        "OPERATOR_DECISION": "运算器决策",
        "OPERATOR_DISCONNECTED": "运算器断开",
    }
    return type_map.get(ev.type.name, f"事件: {ev.type.name}")


def _event_severity(ev: SimulationEvent) -> str:
    """根据事件类型判断严重度"""
    critical = {"BUNKER_ALERT", "SLOT_OVERBOOK", "DISRUPTION", "DISRUPTION_START",
                "BOOKING_CANCELLED", "BOOKING_ROLLED", "OPERATOR_DISCONNECTED"}
    warning = {"VESSEL_SPEED_CHANGE", "PORT_CONGESTION_CHANGE", "SCHEDULE_DEVIATION",
               "SLOT_CLOSE", "SIM_PAUSE", "SIM_STOP"}
    error_types = {"DISRUPTION_END", "CONTAINER_REPO"}

    if ev.type.name in critical:
        return "critical"
    if ev.type.name in warning:
        return "warning"
    if ev.type.name in error_types:
        return "error"
    return "info"
