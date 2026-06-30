# Phase 3 — 前后端联调

> 基于: 00-项目底盘评估与修复计划.md
> 优先级: P1
> 依赖: Phase 1 + Phase 2 完成
> 预计工时: 3-5 天

---

## 目标

移除前端的 Mock 数据，使用真实的 API 和 WebSocket 数据驱动 UI，实现端到端的仿真可视化。

---

## 任务分解

### Task 3.1 — 前端接入真实仿真状态

**文件**: `frontend/src/stores/simulationStore.ts`

**问题**: 前端时间在客户端独立累加（`App.tsx:183-188`），与后端完全解耦。

**方案**: 
- 将时间推进改为由后端 WebSocket 推送驱动
- `simulationStore` 增加 `fromAPI(data)` 方法，直接覆盖状态
- 移除 `setInterval` 时间推进逻辑
- 添加定时轮询 `/api/v1/simulation/state` 作为兜底（WebSocket 断开时）

**验收标准**:
- [ ] 前端仿真时间与后端一致
- [ ] WebSocket 重连后自动同步

---

### Task 3.2 — 移除 Mock 数据

**文件**: `frontend/src/App.tsx`

**问题**: `MOCK_VESSELS`, `MOCK_OPERATORS`, 图表随机数等硬编码数据。

**方案**:
- 删除所有 `MOCK_*` 常量
- 删除 `catch` 中的 fallback 逻辑
- 删除前端时间推进的 `useEffect`
- 图表数据改为从真实 API 拉取

**验收标准**:
- [ ] 前端启动后不显示 Mock 数据
- [ ] 后端未启动时有明确的错误提示（非静默降级）

---

### Task 3.3 — WebSocket 实时推送

**后端**: `backend/liner_odyssey/api/websocket.py`

**前端**: `frontend/src/api/websocket.ts`

**方案**:
1. 后端实现 WebSocket 端点，将 EventBus 的外部监听器挂载到 WS
2. 事件序列化为 JSON，按事件类型分发
3. 前端根据事件类型更新对应 store（船舶位置、KPI、告警等）

**后端改动**:
```python
# websocket.py
class WebSocketManager:
    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus
        self.event_bus.add_external_listener(self._on_event)

    async def _on_event(self, event: SimulationEvent):
        # 广播到所有已连接的 WS 客户端
        ...
```

**验收标准**:
- [ ] 仿真启动后，前端实时收到船舶位置更新
- [ ] 港口拥堵变化实时推送到前端
- [ ] 突发事件在前端告警面板显示

---

### Task 3.4 — 图表数据真实化

**文件**: `frontend/src/App.tsx`

**方案**:
- 航线利用率图表 → 从 `statsApi.global()` 或 `/api/v1/statistics/routes` 获取
- 运费收入图表 → 从财务指标 API 获取
- KPI 面板 → 直接从 `simulationStore` 和 `vesselStore` 读取

**验收标准**:
- [ ] 所有图表显示真实数据
- [ ] 数据随时间变化自动更新

---

## 实施日志

| 日期 | 任务 | 完成内容 | 备注 |
|------|------|---------|------|
| 2026-06-27 | 3.1a | SimulationStore 增加 fromAPI 方法、metrics 字段、pollState 轮询 | 字段驼峰映射：is_paused→isPaused |
| 2026-06-27 | 3.1b | App.tsx 移除 setInterval 本地时间推进，改为后端轮询 | 1s(运行)/5s(停止), health check 检测后端 |
| 2026-06-27 | 3.2 | 删除 MOCK_VESSELS/MOCK_OPERATORS 及 catch fallback | 后端离线显示明确错误提示 |
| 2026-06-27 | 3.3a | 后端 websocket.py: WebSocketManager 挂载到 EventBus 外部监听器 | WS 端点 /api/v1/ws |
| 2026-06-27 | 3.3b | 前端 App.tsx 集成 wsClient，注册 VESSEL_AT_SEA/ARRIVE/DISRUPTION 监听 | 自动重连 5s |
| 2026-06-27 | 3.4 | 图表数据改用 routes/vessels 真实数据计算 | KPI 已运输(TEU)从 metrics 读取 |
