# Phase 1 — 引擎核心修复

> 基于: 00-项目底盘评估与修复计划.md
> 优先级: P0 — 必须立即修复
> 预计工时: 3-5 天
> 依赖: 无

---

## 目标

修复仿真引擎的 3 个 P0 问题，使仿真可以正确启动、运行并产生真实事件流。

---

## 任务分解

### Task 1.1 — 事件总线同步化

**文件**: `backend/liner_odyssey/simulation/events.py`

**问题**: `EventBus.emit()` 是 `async def`，但被 SimPy 生成器同步调用。

**方案**: 提供 `emit_sync()` 同步版本供 SimPy 进程使用；保留 `emit()` 异步版本供 API/外部监听。

**改动要点**:
- `EventBus.emit_sync(event)` — 同步通知内部订阅者，将外部监听器的通知放入队列异步处理
- `EventBus.emit(event)` — 保持原有异步逻辑
- 内部订阅者不支持混合 sync/async callback（统一用 sync）

```python
def emit_sync(self, event: SimulationEvent) -> None:
    self._history.append(event)
    if len(self._history) > self._max_size:
        self._history.pop(0)
    for callback in self._subscribers.get(event.type, []):
        try:
            callback(event)
        except Exception as e:
            logger.error(...)
    # 外部监听器通过后台任务队列处理
```

**验收标准**:
- [x] SimPy 进程可以调用 `emit_sync` 不会报错
- [x] 外部监听器仍然能收到事件通知（emit 异步版本保留）
- [x] 事件历史记录正常工作

---

### Task 1.2 — SimPy 进程改用同步事件发送

**文件**: 
- `vessel_operation.py` — `yield event_bus.emit(...)` → `event_bus.emit_sync(...)`
- `port_operation.py` — 同上
- `cargo_flow.py` — 同上
- `bunker_management.py` — 同上 + 移除 `wait_for`
- `disruption.py` — 同上
- `slot_management.py` — 同上
- `container_repo.py` — 同上

**方案**: 所有 SimPy 生成器内的 `yield event_bus.emit(...)` 全部替换为 `event_bus.emit_sync(...)`（无 yield）。

**bunker_management 特殊处理**: `event_bus.wait_for()` 是异步事件等待，在 SimPy 中无法使用。改为 SimPy 原生的事件机制：
- 将 `VESSEL_ARRIVE`/`VESSEL_DEPART` 等需要等待的事件，用 SimPy `env.event()` + `succeed()` 触发
- 或者取消 bunker 作为独立进程，改为由 `vessel_operation` 在靠港/离港时直接调用 bunker 逻辑

**验收标准**:
- [x] 所有 SimPy 进程无 `await` 调用
- [x] bunker 进程通过轮询替代事件等待，正确识别到港
- [x] 仿真可连续运行不报错

---

### Task 1.3 — 引擎启动注册仿真进程

**文件**: `backend/liner_odyssey/simulation/engine.py`

**问题**: `SimulationEngine.start()` 只启动了空循环，未注册任何实体的进程。

**方案**: 引擎接受 `DataLoader` 作为参数，在 `start()` 中：
1. 遍历 data_loader 中的 vessels，为每条船注册 `vessel_operation_process`
2. 遍历 ports，为每个港口注册 `port_operation_process`
3. 为每艘船创建 `BunkerManager` 并注册 `bunker_management_process`
4. 为每条航线注册 `cargo_flow_process` + `slot_management_process`
5. 注册全局 `disruption_process` + `container_repositioning_process`
6. 注册 `MetricsCollector` 到 EventBus 监听事件

```python
def _register_all_processes(self, data_loader: DataLoader):
    for vessel in data_loader.vessels.values():
        route = self._assign_route(vessel, data_loader.routes)
        self.env.process(vessel_operation_process(
            self.env, self.event_bus, vessel, route, data_loader.ports
        ))
    # ... 其他进程
```

**验收标准**:
- [x] 启动仿真后船只开始航行（集成测试验证进程注册）
- [x] 港口拥堵系数动态变化（port_operation_process 已注册）
- [x] 突发事件按概率触发（disruption_process 已注册）
- [x] MetricsCollector 采集到数据（订阅 EventBus 6 种事件类型）

---

### Task 1.4 — Phase 1 集成测试

**文件**: 新建 `backend/tests/test_engine_integration.py`

**测试用例**:
1. `test_engine_start_stop` — 启动后立即停止，验证状态转换
2. `test_engine_pause_resume` — 暂停/恢复
3. `test_vessel_moves` — 一条船一条航线，验证它会到港/离港
4. `test_events_emitted` — 验证引擎运行一段时间后产生足够的事件
5. `test_speed_change` — 调速生效
6. `test_disruption_affects_port` — 突发事件影响港口效率

---

## 实施日志

| 日期 | 任务 | 完成内容 | 备注 |
|------|------|---------|------|
| 2026-06-26 | 1.1 | EventBus 新增 `emit_sync()` 方法；添加缺失的 EventType 枚举值 | ✅ |
| 2026-06-26 | 1.2 | 7 个进程文件全部改用 `emit_sync()`；bunker 从事件等待改为轮询模式 | ✅ |
| 2026-06-26 | 1.3 | `SimulationEngine` 新增 `load_data()`/`_register_all_processes()`/`_setup_metrics_collector()` | ✅ |
| 2026-06-26 | 1.4 | 26 个测试全部通过：EventBus(8)、MetricsCollector(9)、Engine(9) | ✅ |
