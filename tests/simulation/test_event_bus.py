"""EventBus 单元测试"""

import pytest
from liner_odyssey.simulation.events import EventBus, EventType, SimulationEvent


class TestEventBus:
    """事件总线基础功能测试"""

    def test_emit_sync_adds_to_history(self, event_bus):
        """emit_sync 应当写入历史"""
        event = SimulationEvent(
            type=EventType.SIM_START,
            timestamp=0.0,
            source="test",
        )
        event_bus.emit_sync(event)
        history = event_bus.get_history()
        assert len(history) == 1
        assert history[0].type == EventType.SIM_START

    def test_subscribe_receives_sync_event(self, event_bus):
        """订阅者应接收到同步事件"""
        received = []

        def callback(ev):
            received.append(ev)

        event_bus.subscribe(EventType.VESSEL_ARRIVE, callback)

        event_bus.emit_sync(SimulationEvent(
            type=EventType.VESSEL_ARRIVE, timestamp=10.0, source="test",
        ))
        assert len(received) == 1
        assert received[0].timestamp == 10.0

    def test_subscribe_unsubscribe(self, event_bus):
        """取消订阅后不再收到事件"""
        received = []

        def callback(ev):
            received.append(ev)

        event_bus.subscribe(EventType.SIM_START, callback)
        event_bus.unsubscribe(EventType.SIM_START, callback)

        event_bus.emit_sync(SimulationEvent(
            type=EventType.SIM_START, timestamp=0, source="test",
        ))
        assert len(received) == 0

    def test_multiple_subscribers(self, event_bus):
        """多个订阅者都应收到事件"""
        received1, received2 = [], []

        def cb1(ev):
            received1.append(ev)

        def cb2(ev):
            received2.append(ev)

        event_bus.subscribe(EventType.SIM_TICK, cb1)
        event_bus.subscribe(EventType.SIM_TICK, cb2)

        event_bus.emit_sync(SimulationEvent(
            type=EventType.SIM_TICK, timestamp=1.0, source="test",
        ))
        assert len(received1) == 1
        assert len(received2) == 1

    def test_filter_history_by_type(self, event_bus):
        """get_history 应支持按类型过滤"""
        event_bus.emit_sync(SimulationEvent(
            type=EventType.SIM_START, timestamp=0, source="engine",
        ))
        event_bus.emit_sync(SimulationEvent(
            type=EventType.VESSEL_DEPART, timestamp=5, source="vessel",
        ))
        event_bus.emit_sync(SimulationEvent(
            type=EventType.VESSEL_ARRIVE, timestamp=10, source="vessel",
        ))

        depart_events = event_bus.get_history(EventType.VESSEL_DEPART)
        assert len(depart_events) == 1
        assert depart_events[0].timestamp == 5

    def test_history_max_size(self, event_bus):
        """历史应受 max_size 限制"""
        eb = EventBus(max_size=3)
        for i in range(5):
            eb.emit_sync(SimulationEvent(
                type=EventType.SIM_TICK, timestamp=float(i), source="test",
            ))
        history = eb.get_history()
        assert len(history) == 3
        # 最早的两个事件应该已被移除
        assert history[0].timestamp == 2.0

    def test_clear_history(self, event_bus):
        """clear() 应清空历史"""
        event_bus.emit_sync(SimulationEvent(
            type=EventType.SIM_START, timestamp=0, source="test",
        ))
        event_bus.clear()
        assert len(event_bus.get_history()) == 0

    @pytest.mark.asyncio
    async def test_emit_notifies_sync_and_async_subscribers(self, event_bus):
        """异步 emit 应通知同步和异步订阅者"""
        sync_received, async_received = [], []

        def sync_cb(ev):
            sync_received.append(ev)

        async def async_cb(ev):
            async_received.append(ev)

        event_bus.subscribe(EventType.SIM_TICK, sync_cb)
        event_bus.subscribe(EventType.SIM_TICK, async_cb)

        await event_bus.emit(SimulationEvent(
            type=EventType.SIM_TICK, timestamp=5.0, source="test",
        ))
        assert len(sync_received) == 1
        assert len(async_received) == 1

    def test_frontend_payload_maps_vessel_imo_to_vessel_id(self):
        """前端事件 payload 应兼容仿真进程发出的 vessel_imo 字段"""
        event = SimulationEvent(
            type=EventType.VESSEL_AT_SEA,
            timestamp=12.0,
            source="test",
            data={
                "vessel_imo": "IMO1234567",
                "vessel_name": "Test Voyager",
                "latitude": 31.2,
                "longitude": 121.5,
            },
        )

        payload = event.to_frontend_dict()

        assert payload["vessel_id"] == "IMO1234567"
        assert payload["sim_time_hours"] == 12.0
        assert payload["data"]["longitude"] == 121.5
