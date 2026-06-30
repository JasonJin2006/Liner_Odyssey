# Phase 4 — Cesium 炫酷可视化方案

> 基于: 00-项目底盘评估与修复计划.md + 前端现状评估
> 优先级: P1
> 依赖: Phase 3（前后端联调）完成
> 预计工时: 5-8 天

---

## 目标

充分发挥 Cesium 3D 地球引擎的原生能力，将 Liner Odyssey 的仿真数据（船舶轨迹、港口状态、航线网络、排放区域、动态事件等）以**沉浸式、可交互、时间驱动**的方式呈现在前端。

当前 `CesiumView.tsx` 仅包含一个空白 Viewer（隐藏了所有 UI 控件），需扩展为完整的航运仿真可视化面板。

---

## 核心设计原则

1. **时间驱动**：所有可视化实体绑定到 Cesium Clock，仿真时间与地球时间同步，支持回放/快进/暂停
2. **数据驱动**：实体状态由 WebSocket 实时推送更新，不依赖前端自增逻辑
3. **分层渲染**：按视觉层次组织图层（基础地球→港口→航线→船舶→特效→交互），避免视觉过载
4. **交互优先**：点击、悬停、选中跟随等交互贯穿所有实体类型

---

## 任务分解

---

### Task 4.1 — 重建 Cesium 布局与控件体系

**文件**: `frontend/src/components/Cesium/CesiumView.tsx`

**问题**: 当前 Viewer 隐藏了所有控件，连基础的时间线、动画、Home 按钮都没有。仿真数据无从操作。

**方案**:

1. **恢复并定制 Timeline + Animation 控件**
   - 启用 `animation={true}` / `timeline={true}`
   - 设置 Clock 初始范围：`viewer.clock.startTime` / `stopTime` 根据仿真配置动态设定
   - `Clock.multiplier` 初始值设为 3600（1 秒 = 1 小时），倍率列表支持 1x / 10x / 100x / 1000x / 10000x 切换

2. **设置 Clock 行为**
   ```typescript
   viewer.clock.shouldAnimate = false // 默认暂停，由仿真启动触发
   viewer.clock.multiplier = 3600
   viewer.clock.clockStep = ClockStep.SYSTEM_CLOCK_MULTIPLIER
   viewer.clock.clockRange = ClockRange.CLAMPED // 仿真结束时停住
   ```

3. **保留其他 UI（geocoder / baseLayerPicker 等）保持隐藏**
   - 视觉干净，只保留与仿真交互相关的控件

4. **添加自定义控制面板**（覆盖在 Cesium 左上角）
   - 速度倍率选择器（Slider 或 Segmented Control）
   - 当前仿真时间显示（格式化后的 UTC 时间）
   - 实体筛选 Toggle（仅显示选中航线的船、仅显示活跃船等）

5. **Camera 初始位置**
   - 默认飞到亚洲视角（lat=20, lon=110, height=5000km），俯瞰全球主要航线
   - 提供"重置视角"按钮

**验收标准**:
- [ ] 时间线显示仿真时间范围
- [ ] 动画控件可播放/暂停/快进/倒退
- [ ] 速度倍率切换生效，实体运动速度跟随变化
- [ ] 默认视角俯瞰亚洲航线枢纽

---

### Task 4.2 — 港口三维标注系统（P0）

**文件**: `frontend/src/components/Cesium/layers/PortLayer.tsx`（新建）

**方案**:

1. **港口基础标注**
   - 使用 `Entity` + `Billboard`，港口图标样式统一
   - `Label` 显示港口名称（中文优先，如"上海港"）
   - `add()` 时缓存实体引用，便于后续更新状态

2. **港口状态指示器**
   - `Billboard` 颜色（或叠加 Circle）随拥堵系数变化：
     - 绿色（拥堵 < 30%）
     - 黄色（30-70%）
     - 红色（> 70%）
   - 通过 WebSocket 推送的 `PORT_CONGESTION` 事件更新颜色

3. **港口吞吐量环形指示器**
   - 使用 `Ellipse` 或 `Circle` 在地面绘制半透明环
   - 半径与港口当前吞吐量成正比
   - 颜色透明度表示利用率

4. **点击交互**
   - 点击港口弹出 InfoBox 或自定义 Tooltip：
     - 港口名称、区域
     - 当前拥堵率
     - 在港船舶数量
     - 累计装卸 TEU
     - 泊位占用情况

**数据源**:
- 初始数据: `backend/liner_odyssey/data/ports_data/*.py` 中的港口坐标
- 实时数据: WebSocket 事件 `PORT_STATUS_UPDATE` / `PORT_CONGESTION`

**验收标准**:
- [ ] 9 大区域港口在地球上正确标注位置
- [ ] 拥堵系数变化时港口颜色实时更新
- [ ] 点击港口弹出信息面板

---

### Task 4.3 — 船舶动态轨迹与动画系统（P0）

**文件**: `frontend/src/components/Cesium/layers/VesselLayer.tsx`（新建）

**方案**:

1. **船舶实体创建**
   - 每艘船对应一个 `Entity`，使用 `Model`（GLTF 船舶 3D 模型）或 `Billboard`（船舶图标）
   - 初始阶段使用 `Billboard` + 箭头图标简化实现，后续可替换为 GLTF

2. **动态位置更新（SampledPositionProperty）**
   ```typescript
   const position = new SampledPositionProperty()
   // 接收 WS 推送的船舶位置后添加采样点
   position.addSample(julianDate, Cartesian3.fromDegrees(lng, lat, alt))
   // 设置插值方式，使轨迹平滑
   position.forwardExtrapolationType = ExtrapolationType.NONE
   position.backwardExtrapolationType = ExtrapolationType.NONE
   position.interpolationAlgorithm = InterpolationAlgorithm.LAGRANGE
   position.interpolationDegree = 3
   ```
   - 后端通过 WebSocket 以固定间隔（如仿真时间每 6 小时）推送船舶位置
   - 前端累积历史轨迹点，支持回放

3. **船舶航向指示**
   - `Orientation` 使用 `VelocityOrientationProperty` 自动计算方向
   - 船头指向航行方向

4. **轨迹线绘制**
   - `Polyline` 绘制船舶已航行路径
   - 使用 `PolylineGlowMaterialProperty` 带发光效果
   - 颜色区分航线（不同贸易航线不同颜色）

5. **船舶状态可视化**
   - 在港时：Billboard 变为锚定图标（不移动）
   - 航行中：Arrow 图标指向航向
   - 延误时：图标闪烁或叠加黄色警告环
   - 突发事件（恶劣天气/罢工）：叠加红色警告环

6. **选中与跟随**
   - 点击船舶实体，`viewer.flyTo(entity)` 自动拉近视角
   - `viewer.trackedEntity = entity` 保持视角跟随
   - 弹出 InfoBox 显示：船名/IMO/航速/载货 TEU/ETA/当前航段

7. **实体聚合**
   - `EntityCluster` 启用，当缩放级别较远时自动聚合船舶
   - 聚合图标显示该区域船舶数量

**数据源**:
- 初始船舶列表: `GET /api/v1/vessels`
- 实时位置: WebSocket 事件 `VESSEL_POSITION_UPDATE`
- 状态变更: WebSocket 事件 `VESSEL_ARRIVE` / `VESSEL_DEPART`

**验收标准**:
- [ ] 仿真中所有船舶在地球上显示并移动
- [ ] 船舶方向随航向正确旋转
- [ ] 轨迹线持续绘制，不同航线颜色区分
- [ ] 点击船舶弹出信息，视角跟随
- [ ] 缩放远时自动聚类

---

### Task 4.4 — 航线网络可视化（P0）

**文件**: `frontend/src/components/Cesium/layers/RouteLayer.tsx`（新建）

**方案**:

1. **航线绘制**
   - 每条航线用 `Polyline` 连接各挂靠港
   - 使用 `PolylineArrowMaterialProperty` 带方向箭头，表示航行方向
   - 大圆路线（Great Circle Arc）：航路点之间不是直线，而是沿地球表面的最短弧线
   ```typescript
   // 使用大圆路径插值
   const positions = []
   for (let t = 0; t <= 1; t += 0.01) {
     const cartographic = Ellipsoid.geodeticSurfaceProjection.ellipsoid
       .geodesic.interpolateUsingFraction(start, end, t)
     positions.push(cartographic)
   }
   ```

2. **航线标签**
   - `Label` 在航线中点显示航线名称（如 AEC1 / 亚欧航线）
   - 标签跟随缩放，远距离时聚合显示

3. **航线活跃度指示**
   - 航线颜色透明度或宽度根据当前使用率动态变化
   - 使用率 = 实际运行船舶数 / 计划船舶数

4. **交互**
   - 悬停航线显示：航线名/船舶数/平均装载率/准班率
   - 点击航线高亮该航线上所有船舶

**数据源**:
- `GET /api/v1/routes` — 航线定义（挂靠港顺序）
- `GET /api/v1/statistics/routes` — 航线利用率等统计数据

**验收标准**:
- [ ] 所有贸易航线在地球上以大圆路径绘制
- [ ] 航线带方向箭头，区分挂靠顺序
- [ ] 悬停/点击可查看航线信息

---

### Task 4.5 — 排放控制区（ECA）可视化（P2）

**文件**: `frontend/src/components/Cesium/layers/ECALayer.tsx`（新建）

**方案**:

1. **ECA 区域绘制**
   - 使用 `Entity` + `Polygon` + `RectangleGraphics` 或自定义多边形
   - 半透明红色/橙色覆盖层表示 ECA 区域（如北海、波罗的海、北美西海岸等）
   - `material: new PolylineGlowMaterialProperty({ glowPower: 0.2, color: Color.RED.withAlpha(0.3) })`

2. **ECA 区域切换**
   - 图层开关控制显示/隐藏
   - 展开详细面板显示各 ECA 区域的硫排放限制标准

3. **ECA 合规监控**
   - 当船舶进入 ECA 区域时：
     - 触发前端视觉告警（船舶图标变色/闪烁）
     - InfoBox 中显示当前燃油类型是否合规
     - 后端同步推送 `VESSEL_ECA_ENTRY` 事件

**数据源**:
- ECA 区域坐标在 `data/processed/` 中定义（需补充）
- 事件: WebSocket `VESSEL_ECA_ENTRY` / `VESSEL_ECA_EXIT`
- 后端 `domain/bunker.py` 中的 FuelType 枚举可判断是否低硫燃油

**验收标准**:
- [ ] ECA 区域在地球上以半透明多边形显示
- [ ] 船舶进入 ECA 时视觉告警
- [ ] 图层可开关

---

### Task 4.6 — 热力图与空间数据覆盖（P2）

**文件**: `frontend/src/components/Cesium/layers/HeatmapLayer.tsx`（新建）

**方案**:

1. **港口拥堵热力图**
   - 使用 `GroundPrimitive` + `RectangleGeometry` 构建网格化的热力覆盖层
   - 颜色映射：绿色（低拥堵）→ 黄色 → 红色（高拥堵）
   - 数据源：WebSocket 推送的 `PORT_CONGESTION` 事件，按区域聚合

2. **航线密度热力图**
   - 渲染全球航线上的船舶密度分布
   - 高密度区域（马六甲海峡、苏伊士运河、英吉利海峡）显示高亮

3. **航速分布热力图**
   - 各航段船舶平均航速叠加显示
   - 慢速区（待泊、减速航行）与高速区分色显示

**实现要点**:
- Cesium 原生不支持直接渲染热力网格，需要使用 `GroundPrimitive` 逐格绘制
- 或使用 `RectangularSensor`（如果可视范围有限）
- 备选：Canvas 绘制热力图纹理后贴在地球表面作为 `SingleTileImageryProvider`

**验收标准**:
- [ ] 港口拥堵热力图可开关显示
- [ ] 热力图数据跟随仿真实时更新
- [ ] 颜色映射直观可理解

---

### Task 4.7 — 突发事件与告警可视化（P1）

**文件**: `frontend/src/components/Cesium/layers/AlertLayer.tsx`（新建）

**方案**:

1. **突发事件标记**
   - 使用 `Entity` + `Billboard`（警告图标）在地球上标记事件位置
   - 动画脉冲环（`EllipseGraphics` + `StripeMaterialProperty`）周期性扩大缩小
   ```typescript
   entity.ellipse = new EllipseGraphics({
     semiMajorAxis: new ConstantProperty(5000),
     semiMinorAxis: new ConstantProperty(5000),
     material: new StripeMaterialProperty({
       evenColor: Color.RED.withAlpha(0.5),
       oddColor: Color.TRANSPARENT,
       repeat: 5
     })
   })
   ```

2. **事件类型区分**
   - 恶劣天气：蓝色/白色图标（台风/暴风符号）
   - 罢工/劳工行动：红色图标
   - 港口拥堵：橙色图标
   - 设备故障：黄色图标

3. **事件持续时间**
   - 事件创建时设定 `availability` 时间范围
   - 事件结束后自动消失或变为灰色历史标记

4. **告警列表联动**
   - 左侧或底部告警面板列出当前所有活跃事件
   - 点击列表项 → Camera 飞到事件位置
   - 事件按严重程度排序

**数据源**:
- WebSocket 事件 `DISRUPTION_START` / `DISRUPTION_END`
- 后端 `simulation/processes/disruption.py` 中的扰动事件

**验收标准**:
- [ ] 突发事件在地球上以脉冲动画标记
- [ ] 不同事件类型颜色/图标区分
- [ ] 事件结束后标记自动消失
- [ ] 告警面板与地球视角联动

---

### Task 4.8 — 相机控制与视角切换（P1）

**文件**: `frontend/src/hooks/useCameraControl.ts`（新建）

**方案**:

1. **预置视角**
   - **全球概览**：lat=20, lon=110, height=5000km（全亚洲航线枢纽）
   - **大西洋/太平洋**：分别切换到东西半球视角
   - **航线聚焦**：选中某航线后，Camera 沿航线路径做飞行轨迹
   - **船舶跟随**：选中某船舶后，Camera 锁定并在其后上方跟随

2. **飞行动画**
   ```typescript
   viewer.camera.flyTo({
     destination: Cartesian3.fromDegrees(lng, lat, height),
     orientation: {
       heading: CesiumMath.toRadians(0),
       pitch: CesiumMath.toRadians(-45),
       roll: 0
     },
     duration: 2
   })
   ```

3. **右键菜单**
   - `ScreenSpaceEventHandler` 注册右键事件
   - "聚焦此区域"、"测量距离"、"标记航路点"

4. **键盘快捷键**
   - `Space`：暂停/恢复仿真
   - `F`：跟随/取消跟随当前选中实体
   - `R`：重置到全球视角
   - `+` / `-`：调整时间倍率

**验收标准**:
- [ ] 预置视角切换流畅
- [ ] 船舶选中后自动跟随
- [ ] 快捷键起效

---

### Task 4.9 — CZML 数据驱动渲染（P3 性能优化）

**文件**: `frontend/src/api/czmlGenerator.ts`（新建）

**方案**:

1. **后端生成 CZML**
   - 仿真引擎在运行过程中，将关键状态（船舶轨迹、港口事件）序列化为 CZML 格式
   - 提供单独的 REST 端点 `GET /api/v1/simulation/czml` 返回完整 CZML 文档
   - 增量更新端点 `GET /api/v1/simulation/czml/updates?since=<time>` 返回增量包

2. **前端加载 CZML**
   - `viewer.dataSources.add(CzmlDataSource.load(url))`
   - CZML 天然绑定 Clock 系统，自动支持时间回放
   - 增量包通过 `CzmlDataSource.process` 动态追加

3. **适用场景**
   - 仿真初始化时批量加载所有船舶历史轨迹
   - 适用于需要大量实体的场景（100+ 船舶同时运行）
   - 减少前端逐条处理 WS 消息的开销

**验收标准**:
- [ ] CZML 端点返回合法 CZML 文档
- [ ] 前端通过 CZML DataSource 正确渲染
- [ ] 增量更新生效

---

### Task 4.10 — 可视化状态同步 Store（基础设施）

**文件**: `frontend/src/stores/cesiumStore.ts`（新建）

**方案**:

1. **Store 结构**（使用 Zustand）
   ```typescript
   interface CesiumStore {
     // 视图状态
     currentView: 'global' | 'route' | 'vessel'
     trackedVesselId: string | null
     clockMultiplier: number
     isPaused: boolean
     // 图层开关
     layerVisibility: {
       ports: boolean
       vessels: boolean
       routes: boolean
       eca: boolean
       heatmap: boolean
       alerts: boolean
     }
     // 选中实体
     selectedEntity: {
       type: 'vessel' | 'port' | 'route' | 'alert' | null
       id: string | null
       data: any
     }
     // 动作
     setView: (view: string) => void
     toggleLayer: (layer: string) => void
     selectEntity: (entity: SelectedEntity | null) => void
     trackVessel: (imo: string | null) => void
     setClockMultiplier: (mult: number) => void
   }
   ```

2. **Events → Store → View**
   - WebSocket 事件 → 更新 Store → React 组件重新渲染
   - 避免直接在组件中操作 Viewer 原生 API（通过 Resium 的 Props 驱动）

**验收标准**:
- [ ] Store 定义完整
- [ ] 图层开关控制各 Layer 组件的挂载/卸载
- [ ] 选中实体在 Store 中可用

---

## 各 Task 依赖关系

```
Task 4.10 (CesiumStore)
  ├── Task 4.1 (布局与控件) — 独立
  ├── Task 4.2 (港口标注) — 依赖 CesiumStore
  ├── Task 4.3 (船舶轨迹) — 依赖 CesiumStore + WebSocket(Phase 3)
  ├── Task 4.4 (航线网络) — 依赖 CesiumStore
  ├── Task 4.5 (ECA 区域) — 依赖 CesiumStore
  ├── Task 4.6 (热力图) — 依赖 CesiumStore
  ├── Task 4.7 (告警系统) — 依赖 CesiumStore + WebSocket(Phase 3)
  ├── Task 4.8 (相机控制) — 依赖 CesiumStore
  └── Task 4.9 (CZML) — 独立，P3 优先级
```

**推荐实施顺序**:
1. **Task 4.10** — CesiumStore（基础设施）
2. **Task 4.1** — 布局与控件（让 Cesium 可用）
3. **Task 4.4** + **Task 4.2** — 航线 + 港口（静态数据，快速出效果）
4. **Task 4.3** — 船舶轨迹（动态数据，核心功能）
5. **Task 4.7** — 告警系统（提升交互感）
6. **Task 4.8** — 相机控制（增强体验）
7. **Task 4.5** + **Task 4.6** — ECA + 热力图（增值功能）
8. **Task 4.9** — CZML（性能优化）

---

## Cesium 原生 API 参考速查

| 能力 | Cesium API | 本项目用途 |
|------|-----------|-----------|
| 动态位置插值 | `SampledPositionProperty` + `Lagrange` | 船舶轨迹平滑 |
| 方向自动计算 | `VelocityOrientationProperty` | 船头指向航向 |
| 大圆航线 | `Ellipsoid.geodesic` | 航线绘制 |
| 发光轨迹线 | `PolylineGlowMaterialProperty` | 船舶尾迹 |
| 时间驱动 | `Clock` + `Timeline` | 仿真回放 |
| 实体聚合 | `EntityCluster` | 多船区域聚合 |
| 点击拾取 | `ScreenSpaceEventHandler` | 实体交互 |
| 3D 模型 | `ModelGraphics` / GLTF | 船舶 3D 模型 |
| 区域多边形 | `Polygon` + `Rectangle` | ECA 区、热力图 |
| 时间范围 | `TimeIntervalCollection` + `Availability` | 事件持续时间 |
| 数据源加载 | `CzmlDataSource` / `GeoJsonDataSource` | 批量数据渲染 |
| 相机飞行 | `Camera.flyTo()` | 视角切换 |
| 滚动动画 | `CallbackProperty` | 脉冲动画、状态变化 |
| 地表覆盖 | `GroundPrimitive` | 热力图网格 |

---

## 实施日志

| 日期 | 任务 | 完成内容 | 备注 |
|------|------|---------|------|
| — | — | 待实施 | — |
