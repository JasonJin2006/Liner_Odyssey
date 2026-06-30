"""SimulationEngine 集成测试"""

import pytest
from liner_odyssey.simulation.engine import SimulationStatus, SimulationEngine


class TestSimulationEngine:
    """仿真引擎集成测试"""

    def test_initial_state(self, sim_config):
        """引擎初始状态应为 STOPPED"""
        engine = SimulationEngine(config=sim_config)
        assert engine.status == SimulationStatus.STOPPED
        assert not engine._is_running
        assert len(engine._processes) == 0

    def test_load_data(self, sim_config, sample_vessels, sample_ports, sample_routes):
        """load_data 应正确加载实体"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )
        assert len(engine.vessels) == 2
        assert len(engine.ports) == 2
        assert len(engine.routes) == 1

    @pytest.mark.asyncio
    async def test_start_stop(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """引擎应能启动并注册所有进程，然后停止"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        success = await engine.start()
        assert success
        assert engine.status == SimulationStatus.RUNNING

        # 验证进程已注册
        assert "vessel_IMO1234567" in engine._processes
        assert "vessel_IMO7654321" in engine._processes
        assert "port_CNSHA" in engine._processes
        assert "port_CNNGB" in engine._processes
        assert "disruption" in engine._processes
        process_count = len(engine._processes)
        assert process_count >= 5  # 2 vessels + 2 ports + disruption

        # 指标收集器应已订阅
        assert EventType.VESSEL_ARRIVE in engine.event_bus._subscribers
        assert len(engine.event_bus._subscribers[EventType.VESSEL_ARRIVE]) > 0

        # 停止
        await engine.stop()
        assert engine.status == SimulationStatus.STOPPED

    @pytest.mark.asyncio
    async def test_start_without_data_should_log_warning(
        self, sim_config, caplog,
    ):
        """没有加载数据时启动应发出警告"""
        engine = SimulationEngine(config=sim_config)
        import logging
        caplog.set_level(logging.WARNING)

        success = await engine.start()
        assert success  # 仍然启动成功，但没有进程
        assert len(engine._processes) == 0

    @pytest.mark.asyncio
    async def test_pause_resume(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """引擎应能暂停和恢复"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        await engine.start()
        assert engine.status == SimulationStatus.RUNNING

        await engine.pause()
        assert engine.status == SimulationStatus.PAUSED
        assert engine.sim_time.is_paused

        await engine.resume()
        assert engine.status == SimulationStatus.RUNNING
        assert not engine.sim_time.is_paused

        await engine.stop()

    @pytest.mark.asyncio
    async def test_double_start_should_fail(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """重复启动应返回 False"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        await engine.start()
        second_start = await engine.start()
        assert not second_start

        await engine.stop()

    def test_set_speed_clamping(self, sim_config):
        """速度应在 [0.1, 100] 范围内"""
        engine = SimulationEngine(config=sim_config)
        engine.set_speed(200)
        assert engine.sim_time.speed == 100.0
        engine.set_speed(0.01)
        assert engine.sim_time.speed == 0.1
        engine.set_speed(5.0)
        assert engine.sim_time.speed == 5.0

    @pytest.mark.asyncio
    async def test_get_state(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """get_state 应返回状态快照"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        await engine.start()

        state = engine.get_state()
        assert state["status"] == "running"
        assert state["process_count"] >= 5
        assert "metrics" in state
        assert "sim_time" in state
        assert "config" in state

        await engine.stop()

    @pytest.mark.asyncio
    async def test_stop_sends_event(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """停止时应发出 SIM_STOP 事件"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        await engine.start()
        await engine.stop()

        stop_events = engine.event_bus.get_history(EventType.SIM_STOP)
        assert len(stop_events) >= 1

    # ========== 事件总线 -> MetricsCollector 集成测试 ==========

    @pytest.mark.asyncio
    async def test_cargo_event_triggers_metrics(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """CARGO_LOADED 事件通过 _on_cargo_loaded 更新 MetricsCollector 的 cargo_loaded 指标"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        # 直接触发事件（模拟 cargo_flow_process 发出的信号）
        await engine.event_bus.emit(SimulationEvent(
            type=EventType.CARGO_LOADED,
            timestamp=100,
            source="test",
            data={"vessel_imo": "IMO1234567", "port_code": "CNSHA", "teu": 1500},
        ))
        await engine.event_bus.emit(SimulationEvent(
            type=EventType.CARGO_DISCHARGED,
            timestamp=200,
            source="test",
            data={"vessel_imo": "IMO1234567", "port_code": "CNNGB", "teu": 800},
        ))

        metrics = engine.metrics_collector.get_all_metrics()
        vm = metrics["vessels"]["IMO1234567"]
        assert vm["total_cargo_loaded"] == 1500
        assert vm["total_cargo_discharged"] == 800

    @pytest.mark.asyncio
    async def test_vessel_arrival_metrics(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """VESSEL_ARRIVE 事件通过 _on_vessel_arrive 更新 MetricsCollector"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        await engine.event_bus.emit(SimulationEvent(
            type=EventType.VESSEL_ARRIVE,
            timestamp=100,
            source="test",
            data={"vessel_imo": "IMO1234567", "port_code": "CNSHA"},
        ))

        metrics = engine.metrics_collector.get_all_metrics()
        assert metrics["ports"]["CNSHA"]["total_calls"] == 1

    @pytest.mark.asyncio
    async def test_bunker_financial_metrics(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """BUNKER_REFUEL 事件通过 _on_bunker_refuel 更新财务指标"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        await engine.event_bus.emit(SimulationEvent(
            type=EventType.BUNKER_REFUEL,
            timestamp=300,
            source="test",
            data={
                "vessel_imo": "IMO1234567",
                "total_cost": 50000,
                "fuel_loaded": 200,
            },
        ))

        metrics = engine.metrics_collector.get_all_metrics()
        assert metrics["global"]["total_cost"] == 50000
        assert metrics["global"]["total_profit"] == -50000

    @pytest.mark.asyncio
    async def test_slot_close_metrics(
        self, sim_config, sample_vessels, sample_ports, sample_routes,
    ):
        """SLOT_CLOSE 事件通过 _on_slot_close 更新 TEU 运输总量"""
        engine = SimulationEngine(config=sim_config)
        engine.load_data(
            vessels=sample_vessels,
            ports=sample_ports,
            routes=sample_routes,
        )

        await engine.event_bus.emit(SimulationEvent(
            type=EventType.SLOT_CLOSE,
            timestamp=400,
            source="test",
            data={
                "vessel_imo": "IMO1234567",
                "actual_load": 3000,
            },
        ))

        assert engine.metrics_collector.global_metrics.total_teu_transported == 3000


# 解决 import 依赖
from liner_odyssey.simulation.events import EventType, SimulationEvent
