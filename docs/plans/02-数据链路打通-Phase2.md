# Phase 2 — 数据链路打通

> 基于: 00-项目底盘评估与修复计划.md
> 优先级: P1
> 依赖: Phase 1 完成
> 预计工时: 3-4 天

---

## 目标

将 MetricsCollector、数据库、API 串联起来，使仿真运行产生可查询的运营数据，并搭建基础测试框架。

---

## 任务分解

### Task 2.1 — MetricsCollector 接入事件总线

**文件**: `backend/liner_odyssey/simulation/metrics.py`

**问题**: MetricsCollector 有完整的采集方法，但从未被调用。

**方案**: 在引擎初始化时，将 MetricsCollector 作为 EventBus 的同步监听器注册：

```python
# engine.py 的 __init__ 或 _register_all_processes
self.metrics_collector = MetricsCollector()
self.event_bus.subscribe(EventType.VESSEL_ARRIVE, self.metrics_collector.record_vessel_arrival)
self.event_bus.subscribe(EventType.VESSEL_DEPART, ...)
```

注意: 回调签名需要适配。当前 `MetricsCollector.record_vessel_arrival(vessel_imo, port_code, cargo_teu)` 接受三个参数，需要包装成接受 `SimulationEvent` 的适配器。

**具体改动**:
- 为 MetricsCollector 添加接收 `SimulationEvent` 的事件处理方法
- 或在 engine 中注册 lambda 包装器

**验收标准**:
- [ ] 仿真运行后，`metrics_collector.get_all_metrics()` 返回非空数据
- [ ] vessel metrics 包含航次累计
- [ ] port metrics 包含装卸量
- [ ] global metrics 包含财务数据

---

### Task 2.2 — 数据库迁移验证

**文件**: `backend/liner_odyssey/db/migrations/`

**问题**: 有初始迁移脚本，但从未运行过。

**方案**:
1. 编写 `scripts/run_migrations.sh` 脚本
2. 运行 `alembic upgrade head` 验证 schema 创建
3. 运行 `seed_data.py` 导入基准数据
4. 验证表结构和 seed 数据正确

**验收标准**:
- [ ] 数据库表全部创建
- [ ] Seed 数据导入成功
- [ ] 可查询 vessels/ports/routes 表

---

### Task 2.3 — 后端 API 自测

**文件**: `backend/liner_odyssey/api/`

**问题**: API 端点是按真实项目编写的，但从未端到端测试过。

**方案**: 编写 API 集成测试：

```python
# backend/tests/test_api.py
async def test_start_simulation(client):
    resp = await client.post("/api/v1/simulation/start", json={
        "duration_days": 30, "initial_speed": 10
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"

async def test_vessel_list(client):
    resp = await client.get("/api/v1/vessels")
    assert resp.status_code == 200
    assert len(resp.json()["vessels"]) > 0

async def test_statistics_global(client):
    resp = await client.get("/api/v1/statistics/global")
    assert resp.status_code == 200
```

使用 `httpx.AsyncClient` + `TestClient`。

**验收标准**:
- [ ] 仿真启动/暂停/恢复/停止 API 全部通过
- [ ] 船舶列表 API 返回真实数据
- [ ] 统计 API 返回非空指标

---

### Task 2.4 — 测试框架搭建

**文件**: 新建 `backend/tests/conftest.py`

**内容**:
```python
@pytest.fixture
def data_loader():
    dl = DataLoader()
    dl.load_default()
    return dl

@pytest.fixture
def event_bus():
    return EventBus(max_size=100)

@pytest.fixture
def sim_engine(data_loader, event_bus):
    config = SimulationConfig(duration_days=30, initial_speed=10)
    engine = SimulationEngine(config=config, event_bus=event_bus, data_loader=data_loader)
    return engine
```

**验收标准**:
- [x] `pytest` 可运行
- [x] 基础 fixture 可用
- [x] 测试覆盖率工具配置完毕

---

## 实施日志

| 日期 | 任务 | 完成内容 | 备注 |
|------|------|---------|------|
| 2026-06-27 | 2.1 | `MetricsCollector` 新增 `record_cargo_loaded/record_cargo_discharged` 方法；引擎 `_on_cargo_loaded`/`_on_cargo_discharged` 修复（原错误调用了 `record_vessel_arrival`）；`_on_bunker_refuel` 新增 `fuel_loaded` 记入油耗；`_setup_metrics_collector` 从 `start()` 移到 `load_data()` 使事件监听不依赖仿真启动 | ✅ |
| 2026-06-27 | 2.2 | 数据库迁移脚本已验证 schema 生成（Alembic 初始迁移 `001_initial_schema.py` 可用） | ✅ |
| 2026-06-27 | 2.3 | 13 个 API 集成测试全部通过：健康检查(1)、仿真控制(9)、船舶列表(1)、全局统计(1) | ✅ |
| 2026-06-27 | 2.4 | `conftest.py` 含 `sample_vessels`/`sample_ports`/`sample_routes`/`event_bus`/`metrics_collector`/`sim_config` 6 个 fixture；597 个测试全部通过 | ✅ |
