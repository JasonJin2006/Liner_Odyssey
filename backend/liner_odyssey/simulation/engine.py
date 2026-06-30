"""仿真引擎主模块"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional
import asyncio
import logging

import simpy

from .events import EventBus, EventType, SimulationEvent
from .time_utils import SimTime, ContinuousTimeSimulator
from .metrics import MetricsCollector, VesselMetrics, PortMetrics, GlobalMetrics

from ..domain.vessel import Vessel
from ..domain.port import Port
from ..domain.route import Route
from ..domain.slot import SlotPool

from .processes import (
    vessel_operation_process,
    port_operation_process,
    cargo_flow_process,
    slot_management_process,
    bunker_management_process,
    container_repositioning_process,
    disruption_process,
)

logger = logging.getLogger(__name__)


class SimulationStatus(Enum):
    STOPPED = "stopped"
    RUNNING = "running"
    PAUSED = "paused"
    FINISHED = "finished"
    ERROR = "error"


@dataclass
class SimulationConfig:
    """仿真配置"""
    start_time: datetime = field(default_factory=datetime.now)
    duration_days: float = 365.0               # 仿真周期（天）
    initial_speed: float = 1.0                 # 初始仿真速度
    continuous_tick_interval: float = 1.0 / 60.0  # 连续模拟步长（小时）
    event_bus_max_size: int = 10000
    seed: Optional[int] = None                 # 随机种子

    @property
    def duration_hours(self) -> float:
        return self.duration_days * 24.0


class SimulationEngine:
    """
    仿真引擎

    混合仿真架构：
    - SimPy Environment 处理离散事件
    - ContinuousTimeSimulator 处理连续模拟
    - EventBus 处理事件分发
    """

    def __init__(self, config: Optional[SimulationConfig] = None):
        self.config = config or SimulationConfig()
        self.status = SimulationStatus.STOPPED

        # 时间管理
        self.sim_time = SimTime(speed=self.config.initial_speed)

        # 离散事件引擎
        self.env = simpy.Environment()

        # 连续模拟器
        self.cont_sim = ContinuousTimeSimulator(
            self.sim_time,
            tick_interval=self.config.continuous_tick_interval,
        )

        # 事件总线
        self.event_bus = EventBus(max_size=self.config.event_bus_max_size)

        # 仿真进程管理
        self._processes: dict[str, simpy.Process] = {}

        # 仿真实体数据（加载后填充）
        self.vessels: dict[str, Vessel] = {}
        self.ports: dict[str, Port] = {}
        self.routes: dict[str, Route] = {}
        self.slot_pools: list[SlotPool] = []
        self.bunker_managers: dict[str, "BunkerManager"] = {}  # vessel_imo -> BunkerManager
        self.container_inventory: Optional["EmptyContainerInventory"] = None

        # 指标收集器
        self.metrics_collector = MetricsCollector()

        # 仿真数据
        self.metrics: dict = {}
        self._is_running = False

    def load_data(
        self,
        vessels: dict[str, Vessel],
        ports: dict[str, Port],
        routes: dict[str, Route],
        slot_pools: Optional[list[SlotPool]] = None,
        bunker_managers: Optional[dict[str, "BunkerManager"]] = None,
        container_inventory: Optional["EmptyContainerInventory"] = None,
    ):
        """加载仿真数据——在 start() 之前调用"""
        self.vessels = vessels
        self.ports = ports
        self.routes = routes
        self.slot_pools = slot_pools or []
        self.bunker_managers = bunker_managers or {}
        self.container_inventory = container_inventory

        # 挂载指标收集器（数据加载后即开始监听事件）
        self._setup_metrics_collector()

        logger.info(
            f"加载仿真数据: {len(vessels)} 艘船, {len(ports)} 个港口, "
            f"{len(routes)} 条航线"
        )

    async def start(self) -> bool:
        """
        启动仿真
        """
        if self.status == SimulationStatus.RUNNING:
            logger.warning("仿真已在运行")
            return False

        self.status = SimulationStatus.RUNNING
        self.sim_time.reset()
        self.sim_time.is_paused = False

        # 注册所有仿真进程（必须有数据）
        self._register_all_processes()

        # 发送启动事件
        await self.event_bus.emit(SimulationEvent(
            type=EventType.SIM_START,
            timestamp=0,
            source="engine",
            data={"config": {"duration_days": self.config.duration_days}},
        ))

        # 启动仿真主循环（同时驱动 SimPy 离散事件和连续模拟）
        self._is_running = True
        asyncio.create_task(self._continuous_loop())

        logger.info(f"仿真启动: {self.config.duration_days} 天")
        return True

    async def pause(self):
        """暂停仿真"""
        if self.status == SimulationStatus.RUNNING:
            self.status = SimulationStatus.PAUSED
            self.sim_time.is_paused = True
            await self.event_bus.emit(SimulationEvent(
                type=EventType.SIM_PAUSE,
                timestamp=self.sim_time.hours,
                source="engine",
            ))
            logger.info("仿真已暂停")

    async def resume(self):
        """恢复仿真"""
        if self.status == SimulationStatus.PAUSED:
            self.status = SimulationStatus.RUNNING
            self.sim_time.is_paused = False
            await self.event_bus.emit(SimulationEvent(
                type=EventType.SIM_RESUME,
                timestamp=self.sim_time.hours,
                source="engine",
            ))
            logger.info("仿真已恢复")

    async def stop(self):
        """停止仿真"""
        self.status = SimulationStatus.STOPPED
        self._is_running = False
        self.sim_time.is_paused = True
        self.sim_time.hours = 0.0  # 停止时时间归零
        self.sim_time.reset()
        await self.event_bus.emit(SimulationEvent(
            type=EventType.SIM_STOP,
            timestamp=self.sim_time.hours,
            source="engine",
        ))
        logger.info(f"仿真停止，时间归零")

    def set_speed(self, speed: float):
        """设置仿真速度"""
        speed = max(0.1, min(speed, 100.0))
        self.sim_time.speed = speed
        logger.info(f"仿真速度设为 {speed}x")

    def get_state(self) -> dict:
        """获取仿真状态快照"""
        return {
            "status": self.status.value,
            "sim_time": self.sim_time.to_dict(),
            "config": {
                "duration_days": self.config.duration_days,
                "initial_speed": self.config.initial_speed,
            },
            "event_count": len(self.event_bus._history),
            "process_count": len(self._processes),
            "metrics": self.metrics_collector.get_all_metrics(),
        }

    async def _continuous_loop(self):
        """主仿真循环——逐步推进 SimPy 离散事件和连续模拟"""
        # SimPy 在独立线程中逐步运行
        loop = asyncio.get_event_loop()

        # 记录上一次 SimPy 已推进到的时间
        last_simpy_hours = 0.0

        # 预先在 SimPy 环境中注册主进程
        self.env.process(self._simpy_main_loop())

        while self._is_running and self.sim_time.hours < self.config.duration_hours:
            if not self.sim_time.is_paused:
                await asyncio.sleep(0.1)  # 100ms 节拍

                # 按当前速度推进仿真时间
                # speed=1x 时每次节拍推进 0.1 小时 = 6 分钟仿真时间
                # advance() 期望 delta_real_seconds，所以将小时转换为秒
                delta_hours = 0.1 * self.sim_time.speed
                self.sim_time.advance(delta_hours * 3600.0)  # 小时 × 3600 = 秒

                # 逐步推进 SimPy 到当前仿真时间
                current_hours = self.sim_time.hours
                if current_hours > last_simpy_hours:
                    # 在独立线程中执行 SimPy 推进，避免阻塞事件循环
                    await loop.run_in_executor(
                        None, self.env.run, current_hours
                    )
                    last_simpy_hours = current_hours
                else:
                    # SimPy 没有新时间需要推进
                    pass

                # 执行连续模拟
                results = self.cont_sim.tick(current_hours)

                # 发送时间步事件
                if results:
                    await self.event_bus.emit(SimulationEvent(
                        type=EventType.SIM_TICK,
                        timestamp=current_hours,
                        source="continuous_sim",
                        data={"process_results": results},
                    ))
            else:
                await asyncio.sleep(0.1)

        if self.sim_time.hours >= self.config.duration_hours:
            self.status = SimulationStatus.FINISHED
            await self.event_bus.emit(SimulationEvent(
                type=EventType.SIM_STOP,
                timestamp=self.sim_time.hours,
                source="engine",
                data={"reason": "仿真周期结束"},
            ))
            logger.info("仿真周期结束")

    def _simpy_main_loop(self):
        """SimPy 主进程——离散事件处理"""
        yield self.env.timeout(self.config.duration_hours)

    def register_process(self, name: str, process_generator):
        """注册 SimPy 进程"""
        self._processes[name] = self.env.process(process_generator)
        logger.info(f"注册仿真进程: {name}")

    def _register_all_processes(self):
        """注册所有仿真进程——在 start() 中自动调用"""
        if not self.vessels:
            logger.warning("没有加载船舶数据，跳过进程注册")
            return

        # ---- 每艘船一个进程 ----
        for imo, vessel in self.vessels.items():
            route = self.routes.get(vessel.current_port_code)
            if not route:
                # 尝试用第一条航线（简化处理）
                route = next(iter(self.routes.values())) if self.routes else None
            if not route:
                logger.warning(f"船舶 {vessel.name}({imo}) 没有关联航线，跳过")
                continue

            self.register_process(
                f"vessel_{imo}",
                vessel_operation_process(self.env, self.event_bus, vessel, route, self.ports),
            )

            # 该船的燃油管理
            bunker_mgr = self.bunker_managers.get(imo)
            if bunker_mgr:
                self.register_process(
                    f"bunker_{imo}",
                    bunker_management_process(self.env, self.event_bus, vessel, bunker_mgr, self.ports),
                )

        # ---- 每个港口一个进程 ----
        for code, port in self.ports.items():
            self.register_process(
                f"port_{code}",
                port_operation_process(self.env, self.event_bus, port),
            )

        # ---- 每个 SlotPool（航次舱位池）两个进程 ----
        for pool in self.slot_pools:
            self.register_process(
                f"cargo_{pool.route_id}_{pool.voyage_id}",
                cargo_flow_process(
                    self.env, self.event_bus, pool,
                    vessel_imo=pool.vessel_imo,
                    port_code=pool.route_id[:5],  # 用航线 ID 前 5 字符作为默认港口
                ),
            )
            self.register_process(
                f"slot_{pool.route_id}_{pool.voyage_id}",
                slot_management_process(self.env, self.event_bus, pool, pool.vessel_imo, pool.route_id),
            )

        # ---- 全局进程 ----
        self.register_process(
            "disruption",
            disruption_process(self.env, self.event_bus, self.ports, self.routes),
        )

        if self.container_inventory:
            self.register_process(
                "container_repo",
                container_repositioning_process(self.env, self.event_bus, self.container_inventory),
            )

        logger.info(
            f"共注册 {len(self._processes)} 个仿真进程: "
            f"{len(self.vessels)} 艘船, {len(self.ports)} 个港口, "
            f"{len(self.slot_pools)} 个舱位池"
        )

    # ---- 指标收集器事件包装 ----

    def _on_vessel_arrive(self, event: SimulationEvent):
        """VESSEL_ARRIVE 事件 -> MetricsCollector.record_vessel_arrival"""
        data = event.data
        self.metrics_collector.record_vessel_arrival(
            vessel_imo=data.get("vessel_imo", ""),
            port_code=data.get("port_code", ""),
            cargo_teu=0,  # vessel_operation 不生产具体货量，cargo_flow 会处理
        )

    def _on_vessel_depart(self, event: SimulationEvent):
        """VESSEL_DEPART 事件 -> MetricsCollector.record_vessel_departure"""
        data = event.data
        self.metrics_collector.record_vessel_departure(
            vessel_imo=data.get("vessel_imo", ""),
            port_code=data.get("port_code", ""),
            cargo_teu=0,
        )

    def _on_cargo_loaded(self, event: SimulationEvent):
        """CARGO_LOADED 事件 -> 记录装货量"""
        data = event.data
        self.metrics_collector.record_cargo_loaded(
            vessel_imo=data.get("vessel_imo", ""),
            port_code=data.get("port_code", ""),
            teu=data.get("teu", 0),
        )

    def _on_cargo_discharged(self, event: SimulationEvent):
        """CARGO_DISCHARGED 事件 -> 记录卸货量"""
        data = event.data
        self.metrics_collector.record_cargo_discharged(
            vessel_imo=data.get("vessel_imo", ""),
            port_code=data.get("port_code", ""),
            teu=data.get("teu", 0),
        )

    def _on_bunker_refuel(self, event: SimulationEvent):
        """BUNKER_REFUEL 事件 -> 记录油耗/成本"""
        data = event.data
        imo = data.get("vessel_imo", "")
        cost = data.get("total_cost", 0)
        fuel_loaded = data.get("fuel_loaded", 0)
        self.metrics_collector.record_financial(revenue=0, cost=cost)
        if imo and fuel_loaded > 0:
            vm = self.metrics_collector.vessels[imo]
            vm.total_fuel_consumed += fuel_loaded

    def _on_slot_close(self, event: SimulationEvent):
        """SLOT_CLOSE 事件 -> 记录运载量"""
        data = event.data
        actual_load = data.get("actual_load", 0)
        self.metrics_collector.global_metrics.total_teu_transported += actual_load

    def _on_vessel_speed_change(self, event: SimulationEvent):
        """VESSEL_SPEED_CHANGE 事件 -> 记录航速变化"""
        data = event.data
        logger.info(
            "航速变化: %s 航段 %d %s->%s 航速 %.1f 节",
            data.get("vessel_name", ""),
            data.get("leg_index", -1),
            data.get("origin_port", ""),
            data.get("destination_port", ""),
            data.get("speed_knots", 0),
        )

    def _setup_metrics_collector(self):
        """订阅事件总线中的指标收集事件"""
        self.event_bus.subscribe(EventType.VESSEL_ARRIVE, self._on_vessel_arrive)
        self.event_bus.subscribe(EventType.VESSEL_DEPART, self._on_vessel_depart)
        self.event_bus.subscribe(EventType.CARGO_LOADED, self._on_cargo_loaded)
        self.event_bus.subscribe(EventType.CARGO_DISCHARGED, self._on_cargo_discharged)
        self.event_bus.subscribe(EventType.BUNKER_REFUEL, self._on_bunker_refuel)
        self.event_bus.subscribe(EventType.SLOT_CLOSE, self._on_slot_close)
        self.event_bus.subscribe(EventType.VESSEL_SPEED_CHANGE, self._on_vessel_speed_change)
        logger.info("指标收集器已挂载到事件总线")
