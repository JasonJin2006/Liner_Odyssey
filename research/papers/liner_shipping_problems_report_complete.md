# 班轮航运运筹学与机器学习问题报告

> 编译日期：2026-06-26
> 目标：为班轮航运仿真平台提供问题定义、数学建模和求解方法的系统化参考

---

# 第一篇：运筹学问题

---

## 1. 班轮航运网络设计问题 (Liner Shipping Network Design Problem - LSNDP)

### 1.1 问题描述
LSNDP 是班轮航运中最核心的战略层问题。给定一组港口、港口间货运需求、可用船队及船舶运营成本，需要设计一组航线（strings/loops），确定每条航线挂靠哪些港口、挂靠顺序，以及为每条航线分配的船型/船数，使得所有需求被满足，总运营成本最小化。

### 1.2 目标函数
$$\min \sum_{r \in \mathcal{R}} c_r \cdot y_r + \sum_{p \in \mathcal{P}} \sum_{q \in \mathcal{P}} \sum_{s \in \mathcal{S}} t_{pq} \cdot x_{pq}^s$$

其中：
- $\mathcal{R}$ = 候选航线集
- $y_r$ = 航线 $r$ 是否启用（二元）
- $c_r$ = 航线 $r$ 的运营成本
- $x_{pq}^s$ = 港口对 $(p,q)$ 经中转方案 $s$ 的货流量
- $t_{pq}$ = 单位运输成本

### 1.3 决策变量
- 航线选择变量（binary）：是否启用某条候选航线
- 航线设计变量（binary）：港口挂靠顺序、挂靠频率
- 货流分配变量（continuous）：各OD对的货物流
- 船舶分配变量（integer）：每条航线分配的船舶数量

### 1.4 约束条件
- 需求满足约束：每个OD对的货运量必须被满足
- 船舶容量约束：每条航线的总载货量不超过分配船舶的总容量
- 航线航期约束：每周固定一班（每周一班是班轮标准）
- 中转次数约束：货物中转次数不超过上限
- 船队规模约束：使用的船舶总数不超过可用数
- 港口作业能力约束（可选）：每个港口的装卸能力有限
- 平衡约束：每条航线的进出口集装箱量需近似平衡

### 1.5 求解方法
| 方法 | 说明 |
|------|------|
| MIP/CPLEX 直接求解 | 小规模实例（≤20 港口） |
| Benders 分解 | 将航线设计（主问题）与货流分配（子问题）分离 |
| 列生成 (Column Generation) | 候选航线数量极大时有效 |
| 大邻域搜索 (LNS) / ALNS | 在大规模实例中使用 |
| 启发式 (GRASP, VNS) | 快速获得高质量近似解 |
| 强化学习 (RL) | 最新趋势，用于搜索航线空间 |
| 近似动态规划 (ADP) | 处理不确定性场景 |

### 1.6 关键参考文献
| 文献 | 核心贡献 |
|------|---------|
| Brouer et al. (2014) "A Base Integer Programming Model and Benchmark Suite for Liner-Shipping Network Design" *Transportation Science* | 提出 LSNDP 基准模型和 LINERLIB 数据集 |
| Mulder & Dekker (2019) "A new formulation for the liner shipping network design problem" *International Transactions in Operational Research* | 改进数学规划模型 |
| Plum et al. (2014) "A MIP model for the LSNDP" | 标准 MIP 公式 |
| Tierney et al. (2019) "Approximate dynamic programming for liner shipping network design" | ADP 方法 |

### 1.7 公开数据集
- **LINERLIB** (linerlib.org)：7个实例，规模从 15-85 个港口、20-100+ 条候选航线，包含 ports.txt, distances.txt, demand_files, fleet_files
  - GitHub: `github.com/or-tools/data/tree/main/linerlib`
  - Google 于 2025 年发步新版 LINERLIB 含 RL 接口
- 其他：MMA-Instances (Maersk 数据衍生)

### 1.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 港口集合 $\mathcal{P}$ | 已知输入 | 仿真平台的世界地图港口节点 |
| 港口间距离 $d_{pq}$ | 已知输入 | 基于航线距离矩阵 |
| OD 需求矩阵 $D_{pq}$ | 已知输入 / 可随机生成 | 见机器学习"货运量预测"部分 |
| 各船型容量 $K_v$ | 已知输入 | 船舶资产配置 |
| 各船型运营成本 $c_v$ | 已知输入 | 燃油、港口费、租船费 |
| 候选航线集 $\mathcal{R}$ | 决策变量 / 预先生成 | 平台可按规则枚举 |
| 航线选择 $y_r$ | **决策变量** | 哪些航线被启用 |
| 挂靠港顺序 | **决策变量** | 每条航线的港口序列 |
| 货流分配 $x_{pq}^s$ | **决策变量** | OD 货流的具体走法 |
| 港口容量上限 | 无关联变量 | 可设为 ∞ 以简化 |
| 时间窗口约束 | 无关联变量 | 可设为忽略（为战略层） |

---

## 2. 船舶部署问题 (Fleet Deployment / Fleet Size and Mix)

### 2.1 问题描述
给定固定的航线网络（各航线的挂靠港、航期已知），决定每条航线分配何种船型、多少艘船，以及是否租船补充，以最小化总成本（含运营成本、燃油成本、租船成本）。

### 2.2 目标函数
$$\min \sum_{r \in \mathcal{R}} \sum_{v \in \mathcal{V}} c_{rv} \cdot x_{rv} + \sum_{r \in \mathcal{R}} c^{\text{charter}}_r \cdot z_r$$

其中 $x_{rv}$ = 航线 $r$ 上分配的 $v$ 型船数量，$z_r$ = 航线 $r$ 的租船数量。

### 2.3 决策变量
- $x_{rv}$（integer）：每条航线各船型的部署数量
- $z_r$（integer）：每条航线的租船数量
- $y_{rv}$（binary）：航线 $r$ 是否使用船型 $v$

### 2.4 约束条件
- 船队可用性约束：$\sum_r x_{rv} \leq N_v$（自有船队上限）
- 航线运力约束：$\sum_v K_v \cdot x_{rv} + K_{\text{charter}} \cdot z_r \geq \text{demand}_r$
- 航期约束：每条航线所需最少船数 = $\lceil \text{round trip time} / \text{service interval} \rceil$
- 船型-航线兼容性约束（吃水深度、港口设备等）

### 2.5 求解方法
- 整数线性规划 (ILP) — 小规模
- 两阶段随机规划 — 需求不确定
- 分布鲁棒优化 (DRO) — 2025 年最新趋势
- 列生成 — 大规模
- 遗传算法 / PSO — 启发式求解

### 2.6 关键参考文献
- Perakis & Jaramillo (1991) "Fleet deployment optimization for liner shipping" *Maritime Policy & Management* — 经典工作
- Gelareh et al. (2025) "Liner fleet deployment and slot allocation problem: A distributionally robust optimization approach" *Transportation Research Part E* — DRO 最新方法
- Meng et al. (2015) "Short-term liner ship fleet planning" *Transportation Science*

### 2.7 公开数据集
- LINERLIB 中包含 fleet 文件（各船型规格）
- 行业数据：Alphaliner, Clarksons 数据库

### 2.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 航线网络 $\mathcal{R}$ | 已知输入 | 已设计的航线集合 |
| 自有船队 $\mathcal{V}$ | 已知输入 | 各船型规格列表 |
| 各船型数量 $N_v$ | 已知输入 | 自有船舶数量 |
| 运营成本 $c_{rv}$ | 已知输入 | 含燃油、港口等 |
| 航程时间 TAT | 已知输入 | 往返时间 = 航程 + 靠港 |
| 需求 $demand_r$ | 已知输入 | 每条航线的预期货量 |
| 部署决策 $x_{rv}$ | **决策变量** | 每条航线分配什么船 |
| 租船决策 $z_r$ | **决策变量** | 是否租船补充 |
| 租船市场费率 | 无关联变量 | 可设为 ∞（无租船） |

---

## 3. 船舶调度与航速优化 (Vessel Scheduling with Speed Optimization)

### 3.1 问题描述
在航线、船型、船期已定的情况下，确定每艘船在每个航段（leg）的航行速度，以使得船舶按预定时刻表准点到达各挂靠港，同时最小化燃油成本和可能的延时惩罚成本。

### 3.2 目标函数
$$\min \sum_{r \in \mathcal{R}} \sum_{l \in \mathcal{L}_r} \big[ \alpha \cdot (v_{rl})^{\beta} \cdot d_{rl} \big] + \sum_{r} p \cdot \max(0, t^{\text{arrival}} - t^{\text{schedule}})$$

其中 $v_{rl}$ 为航段 $l$ 的航速，燃油消耗与航速呈指数关系（$\beta \approx 2.5-3.5$）。

### 3.3 决策变量
- $v_{rl}$（continuous）：每个航段的航速
- $t^{\text{arrival}}_{rp}$（continuous）：船舶在港口 $p$ 的抵港时刻
- $t^{\text{departure}}_{rp}$（continuous）：离港时刻

### 3.4 约束条件
- 航速上下界：$v_{\min} \leq v_{rl} \leq v_{\max}$
- 航段时间约束：$t^{\text{departure}}_{rp} - t^{\text{arrival}}_{rp} = d_{rl}/v_{rl}$
- 靠泊时间约束：$t^{\text{departure}}_{rp} \geq t^{\text{arrival}}_{rp} + b_{rp}$
- 时刻表约束（软/硬）
- 排放控制区 (ECA) 限速（可选）

### 3.5 求解方法
- 二阶锥规划 (SOCP) — 对凸化后的燃油函数
- MINLP 直接求解 — 小规模
- 凸优化 / 线性化 — 将 $1/v$ 变量替换
- 动态规划 — 单个航线
- 多目标优化 — 速度-排放-成本权衡

### 3.6 关键参考文献
- Psaraftis & Kontovas (2013) "Speed models for energy-efficient maritime transportation" *Transportation Research Part B* — 综述
- Meng et al. (2012) "Sailing speed optimization for container ships in a liner shipping network" *Transportation Research Part E*
- Wang et al. (2023) "Vessel scheduling with speed optimization and emission control" — ECA 约束下的调度
- Norstad et al. (2023) "Simultaneous Planning of Liner Ship Speed Optimization, Fleet Deployment"

### 3.7 公开数据集/工具
- AIS (Automatic Identification System) 历史数据
- IMO 碳排放数据集
- 天气/海况数据：ECMWF, NOAA

### 3.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 航线航段 $l \in \mathcal{L}_r$ | 已知输入 | 已定义的航线结构 |
| 航段距离 $d_{rl}$ | 已知输入 | 港口间海运距离 |
| 航速范围 $[v_{\min}, v_{\max}]$ | 已知输入 | 设计航速参数 |
| 时刻表 $t^{\text{schedule}}$ | 已知输入 | 预计划到达时间 |
| 燃油价格 $p_{\text{fuel}}$ | 已知输入 | 可设为常量 |
| 燃油消耗指数 $\beta$ | 已知输入 | 通常在 2.5-3.5 |
| 航速 $v_{rl}$ | **决策变量** | 核心优化变量 |
| 时间分配 | **决策变量** | 各航段时间分配 |
| 靠泊时间 $b_{rp}$ | 无关联变量 | 可设为常量或随机变量 |
| 港口操作效率 | 无关联变量 | 可简化为固定值 |

---

## 4. 集装箱空箱调运 (Empty Container Repositioning - ECR)

### 4.1 问题描述
由于国际贸易的不平衡，大量集装箱空箱堆积在进口大于出口的港口（如欧美），而出口大于进口的港口（如中国）则面临空箱短缺。ECR 需要决策在何时、以何种方式、调运多少空箱到需要的地方，以最小化调运成本（含翻仓、堆存、陆运等）和缺箱惩罚。

### 4.2 目标函数
$$\min \sum_{i,j} c^{\text{repos}}_{ij} \cdot x^{\text{empty}}_{ij} + \sum_i h_i \cdot I_i + \sum_i p^{\text{short}}_i \cdot s^{\text{short}}_i - \sum_i r^{\text{lease}}_i \cdot s^{\text{lease}}_i$$

### 4.3 决策变量
- $x^{\text{empty}}_{ij}$（integer）：$i$ 港口到 $j$ 港口的空箱调运量
- $I_i$（integer）：港口 $i$ 的期末空箱库存
- $s^{\text{short}}_i$（integer）：缺箱数量
- $s^{\text{lease}}_i$（integer）：租箱数量

### 4.4 约束条件
- 库存平衡约束：$I_{i,t} = I_{i,t-1} + \text{inflow} - \text{outflow} - \text{use}_i$
- 需求满足约束：空箱可用量 >= 出口需求
- 船舶空箱容量约束（空箱占用甲板/舱位）
- 可用空箱总量约束
- 租箱/还箱约束（租箱合同条款）

### 4.5 求解方法
- 多商品流模型
- 二阶段随机规划 — 需求不确定
- 鲁棒优化 / 分布鲁棒优化
- 存量策略 (Inventory-based policies)
- 滚动时域优化
- 随机最优控制

### 4.6 关键参考文献
- Song & Dong (2012) "Empty container repositioning" *Handbook of Ocean Container Transport Logistics* — 综述
- Brouer et al. (2018) "Optimization of empty container repositioning in liner shipping"
- Cheaitou & Cariou (2024) "The joint fleet deployment and empty container repositioning problem" *Transportation Research Part E*
- Bravo et al. (2022) "Repositioning and Optimal Re-Allocation of Empty Containers: A Review" *Sustainability*

### 4.7 公开数据集
- LINERLIB — 可用于 ECR 需求派生
- 港口吞吐量统计（UNCTAD, World Bank）
- 各航运公司年报

### 4.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 各港口进出口货量 | 已知输入 | 可绑定 OD 需求矩阵 |
| 港口空箱库存 $I_i$ | 已知输入/状态 | 初始库存 |
| 固定调运成本 $c^{\text{repos}}_{ij}$ | 已知输入 | 海运、翻仓、拖车费等 |
| 堆存费用 $h_i$ | 已知输入 | 日费率 |
| 缺箱惩罚 $p^{\text{short}}_i$ | 已知输入 | 可设为极大值 |
| 租箱费率 $r^{\text{lease}}_i$ | 已知输入 | 可忽略 |
| 调运量 $x^{\text{empty}}_{ij}$ | **决策变量** | 核心变量 |
| 租箱/买箱 | **决策变量** | 可选 |
| 翻仓成本 | 无关联变量 | 可忽略或设为常量比例 |
| 空箱返还时长 | 无关联变量 | 可设为 ∞（忽略） |

---

## 5. 挂靠港口选择与港口轮转 (Port Selection / Port Rotation)

### 5.1 问题描述
给定候选港口集和预期货运需求，选择航线上的挂靠港口及其挂靠顺序（轮向），以最大化航线收益或最小化总成本。包含子问题：决定挂靠/跳港 (port skipping)。

### 5.2 目标函数
$$\max \sum_{p,q} r_{pq} \cdot d_{pq} - \sum_{p \in \text{selected}} (c^{\text{port}}_p + c^{\text{stay}}_p)$$

### 5.3 决策变量
- $z_p$（binary）：港口 $p$ 是否被选择挂靠
- 港口轮向顺序（permutation）
- 各港口的挂靠时长

### 5.4 约束条件
- 航线最大挂靠港数（运营限制）
- 航线总时间约束（需确保航线满足周班要求）
- OD 覆盖约束：被覆盖的 OD 对必须挂靠起讫港口
- 挂靠港的服务能力约束
- 轮向一致性约束（航线需形成闭环）

### 5.5 求解方法
- 混合整数规划
- 旅行商问题变体 (TSP variant)
- 启发式/元启发式
- 双层优化（上层选择港口，下层分配货流）

### 5.6 关键参考文献
- Wang (2021) "Integrated Optimization of Port Rotation Direction and Fleet Deployment" *Journal of Advanced Transportation*
- Brouer et al. (2014) — LSNDP 中已隐含港口选择
- Akyüz & Lee (2020) "Port selection in liner shipping: A review"

### 5.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 候选港口集 | 已知输入 | 仿真平台定义的可挂靠港口 |
| OD 需求矩阵 | 已知输入 | 货运需求 |
| 港口费用 $c^{\text{port}}_p$ | 已知输入 | 港口使费 |
| 最大挂靠港数 | 已知输入 | 运营约束 |
| 挂靠港选择 $z_p$ | **决策变量** | 核心变量 |
| 港口轮向 | **决策变量** | 各港口的顺序 |
| 挂靠时长 | **决策变量** | 可选优化 |
| 港口操作效率 | 无关联变量 | 可忽略 |

---

## 6. 班轮运输中的库存路径问题 (Inventory Routing in Liner Shipping)

### 6.1 问题描述
在班轮航运中，库存路径问题关注港口端的库存管理和船舶调度联合决策。给定多个港口的库存水平、消耗率和生产率，以及船舶在固定航线往返，需要确定船舶的装载/卸载时机和航速，以维持各港口的安全库存水平同时最小化库存和运输成本。

### 6.2 目标函数
$$\min \sum_t \sum_i h_i \cdot I_{i,t} + \sum_t \sum_i p^{\text{stockout}}_i \cdot \max(0, S^{\min}_i - I_{i,t}) + \text{transport cost}$$

### 6.3 决策变量
- 港口 $i$ 在时间 $t$ 的装载/卸载量
- 船舶航行速度
- 各航段的出发/到达时间

### 6.4 约束条件
- 库存动态平衡
- 船舶载货容量
- 安全库存约束（软或硬）
- 时间窗口约束

### 6.5 求解方法
- 混合整数线性规划
- 马尔可夫决策过程 (MDP)
- 近似动态规划
- 滚动时域控制
- 强化学习

### 6.6 关键参考文献
- Christiansen et al. (2022) "Cyclic solutions to a maritime inventory routing problem" *Maritime Transport Research*
- Agra et al. (2023) "Solving a maritime inventory routing problem under uncertainty" *Computational Management Science*
- Song & Furman (2025) "A multi-population multi-objective maritime inventory routing" *Scientific Reports*

### 6.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 各港口库存 $I_{i,t}$ | 已知输入 | 初始库存状态 |
| 消耗/生产率 | 已知输入 | 每天的消耗/产出 |
| 安全库存水平 $S^{\min}_i$ | 已知输入 | 要求的最低库存 |
| 存储成本 $h_i$ | 已知输入 | 单位库存成本 |
| 船舶容量 | 已知输入 | 载货容量 |
| 装/卸量 | **决策变量** | 每个港口的装卸决策 |
| 航速 | **决策变量** | 可选优化 |
| 库存短缺惩罚 $p^{\text{stockout}}$ | 无关联变量 | 可设为 ∞ |
| 提前期 | 无关联变量 | 可忽略 |

---

## 7. 航速优化与排放控制 (Speed Optimization & Emission Control / Decarbonization)

### 7.1 问题描述
在排放控制区域 (ECA) 和碳排放法规（EU ETS, IMO DCS/CII 等）约束下，优化船舶在各航段的航速和燃油切换策略，以最小化总成本（燃油、碳税、合规成本）。

### 7.2 目标函数
$$\min \sum_l \big[ c^{\text{fuel}}(v_l) + c^{\text{carbon}} \cdot em(v_l) + c^{\text{ECA}} \cdot 1_{\text{in ECA}} \big]$$

其中 $em(v_l) = \gamma \cdot v_l^{\delta}$ 为碳排放函数。

### 7.3 决策变量
- 各航段航速 $v_l$
- 是否切换低硫燃油（进入 ECA）
- 是否采用慢速航行的"slow steaming"

### 7.4 约束条件
- IMO CII 评级约束
- EU ETS 配额约束
- ECA 硫排放上限
- 准时到达约束
- 发动机最低/最高转速

### 7.5 求解方法
- 非线性规划 (NLP)
- 多目标优化（成本 vs 排放）
- 凸优化（对凸化处理后的目标）
- 扩展的 SOCP

### 7.6 关键参考文献
- Psaraftis & Kontovas (2020) "Decarbonization of maritime transport" *Transportation Research Part B*
- Zhen et al. (2025) "Distributionally robust optimization of sailing speed, bunkering" *Transportation Research Part C*
- Panagakos et al. (2025) "Joint bunker fuel and freight revenue management" *IJPE*
- Lindstad et al. (2025) "Towards sustainable shipping: ship speed and bunkering" *Atmosphere*

### 7.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| ECA 区域定义 | 已知输入 | 世界地图上标定的区域 |
| 燃油类型及价格 | 已知输入 | HFO, LSFO, MGO 等 |
| 碳税/排放配额价格 | 已知输入 | EU ETS 等相关参数 |
| CII 目标值 | 已知输入 | 年度 CII 评级要求 |
| 航速 $v_l$ | **决策变量** | 优化变量 |
| 燃油切换决策 | **决策变量** | ECA 进/出时切换 |
| 减排技术参数 | 无关联变量 | 可忽略或设为特性 |
| 主机功率曲线 | 无关联变量 | 可简化为航速函数 |

---

## 8. 舱位分配 / 预订控制 / 收益管理 (Slot Allocation / Booking Control / Revenue Management)

### 8.1 问题描述
给定每个航段的有限舱位容量，面对多品类（普通箱、冷藏箱、特种箱）和多优先级（长期合约 vs 即期市场）的预订请求，决定接受或拒绝各请求，以最大化总收益。

### 8.2 目标函数
$$\max \sum_{o,d,t} r_{odt} \cdot x_{odt}$$

其中 $r_{odt}$ 为 OD 对 $(o,d)$ 在时间 $t$ 的运费率，$x_{odt}$ 为接受的量。

### 8.3 决策变量
- $x_{odt}$（integer 或 continuous）：接受的预订量
- $y_{odt}$（binary）：是否接受某个批次订单
- 价格决策（可选）：动态定价下的费率

### 8.4 约束条件
- 每个航段容量约束：$\sum_{o,d} x_{odt} \cdot \delta_{od}^l \leq \text{Cap}_l$
- 长期合约量保证（最低量）
- 多航段共用容量（transshipment）
- 确认与取消动态

### 8.5 求解方法
- 确定性等价 DP — 经典 Littlewood 法则的扩展
- 随机动态规划 — 考虑需求不确定
- 鲁棒优化 — 需求模糊
- 在线优化 / 竞争分析 — 动态预订模式
- 强化学习 — 端到端收益管理

### 8.6 关键参考文献
- Zhou et al. (2025) "Dynamic container slot allocation under an online booking system" *Engineering Optimization*
- Wang et al. (2024) "Dynamic Flexible Allocation of Slots in Container Line Transport" *Sustainability*
- Meng et al. (2018) "A revenue management slot allocation model for liner shipping" *Transportation Research Part E*
- Fisher (2021) "Robust container slot allocation with uncertain demand" *Flexible Services and Manufacturing*

### 8.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 各航段容量 $\text{Cap}_l$ | 已知输入 | 船舶各航段的可用舱位 |
| 各 OD 对运价 $r_{odt}$ | 已知输入 | 即期/合约不同运价 |
| 预订请求到达过程 | 已知输入 | 随机/确定性序列 |
| 长期合约量 | 已知输入 | 最低承诺 |
| 接受量 $x_{odt}$ | **决策变量** | 核心变量 |
| 价格 $r_{odt}$ | **决策变量**（可选） | 动态定价时决策 |
| 取消率 | 无关联变量 | 可设为 0 |
| 加急费/溢价 | 无关联变量 | 可简化 |

---

## 9. 船舶配载 / 积载问题 (Stowage Planning / Container Stowage)

### 9.1 问题描述
给定订单的集装箱种类、重量、目的地港和船舶舱位布局，决定各集装箱在船上的积载位置，以确保船舶稳性、结构应力安全、装载效率，并最小化后续港口调箱（shift）次数。

### 9.2 目标函数
$$\min \left[ \alpha \cdot \sum \text{shifts} + \beta \cdot \sum \text{rehandle costs} \right]$$

或考虑多目标：
- 调箱次数最小化
- 稳性最优（GM 值理想）
- 吃水差优化
- 整船重心最优

### 9.3 决策变量
- $x_{cb}$（binary）：集装箱 $c$ 是否放置在舱位 $b$
- $y_{bc}$（binary）：舱位 $b$ 是否分配给某类箱

### 9.4 约束条件
- 舱位容量约束（每舱位20/40/45英尺、冷藏插座等）
- 堆垛重量约束（上层箱重不超过下层）
- 船舶稳性约束（GM ≥ 安全值）
- 船体应力约束（剪力、弯矩）
- 目的地堆叠约束（后续港口的箱不在上方）
- 危险品隔离约束

### 9.5 求解方法
- 整数规划 (IP/MIP)
- 约束规划 (CP)
- 大规模邻域搜索 (LNS)
- 元启发式（GA, SA, TS）
- 多层分解（Bay 分配 → Stack 优化 → Cell 分配）

### 9.6 关键参考文献
- Ambrosino et al. (2024) "A survey of shipping line Container Stowage Planning problems" *Expert Systems with Applications* — 最新综述
- Pacino et al. (2017) "Shipping Liner Company Stowage Plans: An Optimization Approach" — 启发式方法
- Li et al. (2025) "Large containership stowage planning for maritime logistics" *Advanced Engineering Informatics*

### 9.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 船舶舱位布局 | 已知输入 | Bay/Row/Tier 结构 |
| 待装集装箱列表 | 已知输入 | 尺寸、重量、类型、目的港 |
| 船舶稳性参数 | 已知输入 | GM、吃水、弯矩等 |
| 各港卸箱顺序 | 已知输入 | 靠港顺序决定卸港 |
| 位置变量 $x_{cb}$ | **决策变量** | 决定每个箱的位置 |
| 翻箱/调箱 | **决策变量**（结果） | 因布局产生的操作 |
| 绑扎细节 | 无关联变量 | 可忽略 |
| 危险品细则 | 无关联变量 | 可简化为隔离约束 |

---

## 10. 船期设计与缓冲时间优化 (Timetable Design / Schedule Recovery)

### 10.1 问题描述
在航线和航速约束下，确定船期时刻表（各港口的预计到达/离港时间），包括在关键节点插入缓冲时间，以抵御运营中不可预测的干扰（如港口拥堵、恶劣天气），同时设计干扰后的恢复策略。

### 10.2 目标函数
$$\min \; \mathbb{E}\big[ \text{operating cost} + \text{delay penalty} + \text{recovery cost} \big]$$

或 Robust 版本：$\min \; \text{deterministic cost} + \lambda \cdot \text{risk measure of delays}$

### 10.3 决策变量
- 各港口的预定到达/离港时间
- 各航段的缓冲时间分配
- 干扰发生后的恢复决策（加速、跳港、加速港口操作）

### 10.4 约束条件
- 每周同一天靠港（周班约束）
- 航段所需时间 = 距离/航速 + 缓冲
- 港口工作时间窗口（可选）
- 航速上下界

### 10.5 求解方法
- 随机规划
- 鲁棒优化
- 模拟优化 (Simulation-based optimization)
- 马尔可夫决策过程
- 动态规划

### 10.6 关键参考文献
- Mulder & Dekker (2019) "Designing robust liner shipping schedules: Optimizing recovery actions and buffer times" *European Journal of Operational Research*
- Li et al. (2024) "Ship Schedule Recovery Model in Container Liner" *Journal of Transportation Systems Engineering*
- Yang et al. (2024) "Strategy and Impact of Liner Shipping Schedule Recovery under ECA" *JMSE*

### 10.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 航线网络 | 已知输入 | 已设计航线 |
| 港口间距 | 已知输入 | 航段距离 |
| 航速范围 $[v_{\min}, v_{\max}]$ | 已知输入 | 航速限制 |
| 干扰概率分布 | 已知输入 | 港口延误、天气等分布 |
| 延误惩罚成本 | 已知输入 | 延时成本系数 |
| 预定到港时间 | **决策变量** | 核心变量 |
| 缓冲时间分配 | **决策变量** | 航段间缓冲分配 |
| 恢复策略 | **决策变量** | 干扰后的应对方案 |
| 港口操作时间 | 无关联变量 | 可设为固定值 |

---

## 11. 船员调度 (Crew Scheduling)

### 11.1 问题描述
为班轮航运公司的船员制定轮班计划，在满足各国海员劳动法规（MLC 2006）、国际航行许可、航行时间限制和培训要求的前提下，以最小化人力成本。

### 11.2 目标函数
$$\min \sum_{c \in \mathcal{C}} \sum_{p \in \mathcal{P}} c^{\text{crew}}_{cp} \cdot x_{cp} + \sum \text{travel cost for crew changes}$$

### 11.3 决策变量
- $x_{cp}$（binary）：船员 $c$ 是否安排到岗位 $p$
- $y_{cs}$（binary）：船员 $c$ 的服务时间段 $s$

### 11.4 约束条件
- 每艘船的最低配员要求
- 船员最长海上服务时间（通常 ≤ 6个月）
- 船员休息时间要求（工作/休息比例）
- 国籍签证/入境限制
- 船员资格与岗位匹配
- 劳动合同周期约束

### 11.5 求解方法
- 集合覆盖 / 分派模型
- 约束规划 (CP)
- 分支定界法
- 启发式（大规模实例）

### 11.6 关键参考文献
- Fagerholt (2019) "Exact Methods and Heuristics for the Liner Shipping Crew Scheduling Problem" *Computational Logistics* — 代表性工作

### 11.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 船员池 $\mathcal{C}$ | 已知输入 | 船员资质、合同信息 |
| 岗位定义 $\mathcal{P}$ | 已知输入 | 各船舶/岗位需求 |
| 劳动法规参数 | 已知输入 | MLC 相关限制 |
| 人员成本 $c^{\text{crew}}$ | 已知输入 | 工资、差旅等 |
| 分派变量 $x_{cp}$ | **决策变量** | 核心变量 |
| 服务时间 $y_{cs}$ | **决策变量** | 排班计划 |
| 个人所得税/社保 | 无关联变量 | 可忽略 |
| 具体培训细节 | 无关联变量 | 可简化为资质匹配 |

---

## 12. 船舶加油/加注策略 (Bunker Fuel Optimization)

### 12.1 问题描述
给定航线、航速、各港口燃油价格（含不同类型）和排放法规，决定每个靠港的加油量和燃油类型（HFO/LSFO/MGO等），以最小化总燃油成本。这是一个"燃油采购与库存"的联合问题。

### 12.2 目标函数
$$\min \sum_{p} \sum_{f} p_{pf} \cdot q_{pf} + \sum_l c_{\text{emission}}(v_l, \text{fuel type})$$

其中 $q_{pf}$ = 在港口 $p$ 加油油种 $f$ 的量，$p_{pf}$ = 该港口该油种的价格。

### 12.3 决策变量
- $q_{pf}$（continuous）：各港口各油种的加油量
- 各航段的燃油类型选择
- 航速（联合
## 12. 船舶加油/加注策略 (续) (Bunker Fuel Optimization)

### 12.4 约束条件
- 油箱容量约束：总加油量 ≤ 船舶油箱容量
- 燃油消耗与航速的三次方关系
- ECA 内必须使用低硫油
- 燃油价格在不同港口差异大
- 油箱中不同油种的分隔（切换成本）

### 12.5 求解方法
- 混合整数非线性规划 (MINLP)
- 动态规划 — 沿航线逐港决策
- 分布鲁棒优化 (DRO) — 油价不确定
- 马尔可夫决策过程

### 12.6 关键参考文献
- Zhen et al. (2025) "Optimizing bunkering and sailing strategies for sustainable shipping" *Annals of Operations Research*
- Wang et al. (2026) "Joint bunker fuel and freight revenue management in liner shipping" *IJPE*
- Zhang et al. (2026) "Distributionally robust optimization of sailing speed, bunkering" *Transportation Research Part C*

### 12.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 各港口燃油价格 $p_{pf}$ | 已知输入 | 不同油种分价格 |
| ECA 法规要求 | 已知输入 | 哪些区域需低硫油 |
| 油箱容量 | 已知输入 | 船舶油箱上限 |
| 航速-燃油曲线 | 已知输入 | 航速与油耗关系 |
| 加油量 $q_{pf}$ | **决策变量** | 每个港口的加油量 |
| 燃油类型选择 | **决策变量** | 多油种切换 |
| 航速 $v_l$ | **决策变量**（可选联合） | 与加油联合优化 |
| 未来油价预测 | 无关联变量 | 可简化为确定性 |

---

## 13. 货运路径选择 (Cargo Routing)

### 13.1 问题描述
在已建立的班轮航线网络上，给定各 OD 对的货物需求，确定每个集装箱的最优海运路径（可能包含一次或多次中转），以最小化总运输成本和时间。

### 13.2 目标函数
$$\min \sum_{k \in \mathcal{K}} \sum_{l \in \mathcal{L}} c_l \cdot x_k^l + \sum_{k \in \mathcal{K}} \sum_{p \in \mathcal{P}} c^{\text{trans}}_p \cdot y_k^p$$

其中 $k$ = 货物 OD 对，$x_k^l$ = 货物 $k$ 使用航段 $l$ 的量，$y_k^p$ = 在港口 $p$ 中转的量。

### 13.3 决策变量
- $x_k^l$（continuous）：各 OD 对货流在各航段的分配
- $y_k^p$（continuous）：各港口中转量

### 13.4 约束条件
- OD 需求满足：$\sum_{\text{路径}} \text{flow} = \text{demand}_{od}$
- 航段容量约束：$\sum_k x_k^l \leq \text{Cap}_l$
- 港口中转能力约束
- 最多中转次数限制

### 13.5 求解方法
- 多商品流模型 (Multi-commodity Flow)
- 列生成
- 最短路径/最短路分解
- 线性规划（网络流结构保证了整数解）

### 13.6 关键参考文献
- Brouer et al. (2014) — 作为 LSNDP 的子问题
- Pisinger et al. (2025) "Cargo Routing Optimization in Liner Shipping Networks" *CP 2025*
- Meng & Wang (2017) "Optimization in liner shipping" *4OR*

### 13.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 航线网络 | 已知输入 | 已确定的航线和停靠港 |
| OD 需求 $demand_{od}$ | 已知输入 | 港口间货运量 |
| 各航段容量 $Cap_l$ | 已知输入 | 各航段可用舱位 |
| 中转费用 $c^{\text{trans}}_p$ | 已知输入 | 港口中转操作费 |
| 航段费用 $c_l$ | 已知输入 | 单位运输成本 |
| 货流分配 $x_k^l$ | **决策变量** | 核心变量 |
| 中转量 $y_k^p$ | **决策变量** | 各港口中转量 |
| 中转次数限制 | 无关联变量 | 可设为无限制 |

---

## 14. 联盟合作与舱位交换 (Alliance Cooperation / Slot Exchange)

### 14.1 问题描述
在班轮联盟（如 OCEAN Alliance, THE Alliance, 2M/MSC）中，成员公司之间共享运力和舱位，优化舱位互换和联合部署策略，以扩大网络覆盖并降低各自成本。

### 14.2 目标函数
$$\max \sum_{m \in \mathcal{M}} \big[ R_m(\text{slot allocation}) - C_m(\text{fleet deployment, slot ops}) \big]$$

或全局福利最大化。

### 14.3 决策变量
- $x_{m,r,s}$：成员 $m$ 在航线 $r$ 上向联盟分配的舱位数
- 舱位交换量（bilateral exchange）
- 共同航线上的船舶部署

### 14.4 约束条件
- 各成员在该航线的舱位容量上限
- 公平性约束（各方收益合理分配）
- 航线最低服务频率
- 联合运营协议条款

### 14.5 求解方法
- 合作博弈论（Shapley 值分配收益）
- 多目标优化
- 双层优化（联盟设计 vs 成员运营）
- 拍卖/市场机制

### 14.6 关键参考文献
- Zheng et al. (2022) "Bilateral slot exchange and co-allocation for liner alliance carriers" *Advanced Engineering Informatics*
- Li et al. (2023) "Slot co-chartering and capacity deployment optimization" — 舱位联合租赁
- Wang et al. (2026) "Joint optimization of slot and empty container co-allocation for alliances"

### 14.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 联盟成员 $\mathcal{M}$ | 已知输入 | 参与联盟的公司 |
| 各成员航线网络 | 已知输入 | 各公司的初始航线 |
| 舱位容量 | 已知输入 | 各公司分配至联盟的运力 |
| 运营成本结构 | 已知输入 | 各成员的运营成本 |
| 舱位分配 $x_{m,r,s}$ | **决策变量** | 核心变量 |
| 收益分配机制 | **决策变量** | 可选优化 |
| 联盟管理费 | 无关联变量 | 可忽略 |

---

## 15. 风险与韧性管理 (Disruption Management / Resilience)

### 15.1 问题描述
当发生港口关闭、运河堵塞（如苏伊士运河、巴拿马运河）、恶劣天气、罢工等突发中断时，快速决策调整航线、跳港、加速、或增加挂靠港，以最小化中断造成的损失。

### 15.2 目标函数
$$\min \; \text{recovery cost} + \text{penalty for delayed/undelivered cargo} + \text{extra fuel cost}$$

### 15.3 决策变量
- 恢复方案选择（跳港、改线、加速等）
- 改线后的新挂靠顺序
- 更新航速
- 货物重新分配（有的货需从其他航线转运）

### 15.4 约束条件
- 时间窗口约束
- 替代航线可用性
- 货物优先级（贸易合同要求）
- 船舶/航路限制

### 15.5 求解方法
- 实时/近实时的数学规划
- 两阶段随机规划（事前防备 vs 事后恢复）
- 情景分析配合在线算法
- 基于图论的重新路由算法
- 强化学习（训练恢复策略）

### 15.6 关键参考文献
- Li et al. (2023) "Vessel schedule recovery strategy in liner shipping considering disruptions" *Ocean Engineering*
- Yang et al. (2024) "Strategy and Impact of Liner Shipping Schedule Recovery under ECA" *JMSE*
- Lee et al. (2024) "Schedule Disruption Recovery in Liner Shipping Service" *IEEE Access*

### 15.8 仿真平台映射
| 参数/变量 | 类型 | 说明 |
|-----------|------|------|
| 正常运营方案 | 已知输入 | 原计划下的航线、船期 |
| 中断情景 | 已知输入 | 随机/预设的事件 |
| 中断影响参数 | 已知输入 | 持续时间、影响范围 |
| 货物合同惩罚 | 已知输入 | 延误/未交付的成本 |
| 恢复方案选择 | **决策变量** | 跳港、改线、加速等 |
| 重新分配的货流 | **决策变量** | 货物重规划 |
| 替代航线 | **决策变量** | 改线后的路径 |

---

# 第二篇：机器学习问题

---

## ML1. 货运量预测 (Demand / Container Throughput Forecasting)

### 问题描述
预测港口间（OD 对）的集装箱货运需求或港口总吞吐量，时间尺度从周度到年度。

### 模型与方法
| 方法 | 适用场景 |
|------|---------|
| ARIMA / SARIMA | 单变量时间序列，短期预测 |
| LSTM / Bi-LSTM | 多变量，中长期预测 |
| Transformer / Informer | 长序列预测 |
| 混合模型 (CNN-LSTM, VMD-LSTM) | 周期性和非线性特征提取 |
| 图神经网络 (GNN) | 考虑港口间互作网络 |
| 集成学习 (XGBoost, LightGBM) | 特征丰富的回归任务 |

### 特征
- 历史吞吐量
- 宏观经济指标（GDP、PMI、贸易指数）
- 运费指数（SCFI, CCFI, WCI）
- 航线服务情况
- 季节性/周期性特征
- 港口腹地经济指标

### 关键参考文献
- Li et al. (2024) "A hybrid container throughput forecasting model" *Scientific Reports*
- Zhao et al. (2024) "A novel hybrid deep-learning framework for medium-term container port throughput" *Maritime Economics & Logistics*
- Sun et al. (2025) "A comparative evaluation of machine learning approaches for container freight rate prediction" *Journal of Traffic and Transportation Engineering*

### 公开数据集
- SCFI (Shanghai Containerized Freight Index)
- CCFI (China Containerized Freight Index)
- UNCTAD Maritime Transport Statistics
- World Bank Container Port Traffic
- Clarksons Research

### 仿真平台映射
| 参数 | 映射 |
|------|------|
| 历史OD需求 | 仿真输入 → 作为ML训练数据 |
| 预测结果 | 为运筹优化提供需求场景 |
| 经济指标特征 | 外生变量，可从数据库获取 |
| 预测不确定性 | 输入到鲁棒优化/随机规划模块 |
| 港口运营参数 | 可忽略（纯预测问题） |

---

## ML2. 港口延误预测 (Port Delay Prediction)

### 问题描述
预测船舶在特定港口的等待时间和作业时长，用于优化船期和减少靠港拥堵。

### 模型与方法
| 方法 | 说明 |
|------|------|
| 集成回归模型 | XGBoost, Random Forest 实现高精度基线 |
| 混合回归堆叠模型 | 多种基础模型的集成 |
| 时序预测模型 | LSTM, TCN |
| 因果推理框架 | 结合 AIS 和港口数据做因果推断 |

### 特征
| 特征类别 | 示例 |
|---------|------|
| 船舶特征 | 船型、吨位、船龄、IMO号 |
| 港口特征 | 港口规模、泊位利用率、潮汐 |
| 天气/海况 | 风速、浪高、能见度 |
| 时间特征 | 季节、月份、星期、一天中的时段 |
| 拥堵指标 | 在港船舶数、泊位占用率 |
| 历史延误 | 近期该港口的平均延误时间 |
| 航程特征 | 上个港口的延误、航程时间、最后到港时间 |

### 关键参考文献
- Wen et al. (2025) "High-accuracy prediction of vessels' ETA" *Maritime Transport Research*
- Li et al. (2025) "Predicting Ship Waiting Times Using Machine Learning" *IEEE Access*
- Liu et al. (2026) "A Retrieval-Enhanced Transformer for Multi-Step Port Delay Prediction" *arXiv:2605.15937*
- Wang et al. (2026) "Maritime transit delay prediction with causal inference and machine learning" *Ocean Engineering*

### 仿真平台映射
| 参数 | 映射 |
|------|------|
| 船舶特征 | 仿真中船舶实体属性 |
| 港口/泊位特征 | 仿真中港口实体属性 |
| 天气数据 | 可让仿真加入天气模块 |
| 拥堵指标 | 仿真中实时计算的 KPI |
| 预测结果 → 船期优化 | 输出到调度/恢复模块 |
| 实时 AIS 轨迹 | 无关联（仿真中由引擎驱动） |

---

## ML3. ETA 预估 (Estimated Time of Arrival Prediction)

### 问题描述
根据船舶当前位置、航速、天气和港口信息，预测船舶到达下一挂靠港或多个后续港口的精确时间。

### 模型与方法
| 方法 | 说明 |
|------|------|
| LSTM / Seq2Seq | 处理航迹序列 |
| Encoder-Decoder with Attention | 处理多段航程的复合特征 |
| 混合回归模型 (Stacking) | 多种模型集成 |
| Transformer + AIS | 最新的 LLM 辅助方法 |
| GNN | 考虑船舶间的交互 |

### 特征
- 当前位置（纬度/经度）
- 当前航速、航向
- 距离下一港的距离
- 天气条件（风速、风向、浪高）
- 历史航速特征
- 港口拥堵状态
- 先前航段的延误累积
- 吃水深度（部分港口受限）

### 关键参考文献
- Alsalama et al. (2025) "High-accuracy prediction of vessels' ETA in seaports" *Maritime Transport Research*
- Mo et al. (2022) "Deep learning models for vessel's ETA prediction" *FMS Journal*
- Wang et al. (2024) "Enhancing Prediction Accuracy of Vessel Arrival Times Using Machine Learning" *JMSE*

### 公开数据集
- AIS Historical Data (MarineCadastre, EMSA)
- Port call data (Lloyd's List, IHS Markit)
- GitHub: OllyC1/Maritime_eta_prediction

### 仿真平台映射
| 参数 | 映射 |
|------|------|
| 船舶动态 | 仿真引擎实时位置、航速 |
| 航段距离 | 仿真地图的距离矩阵 |
| 天气条件 | 天气模块输出 |
| 港口拥堵 | 仿真中的实时队列状态 |
| ETA 输出 | → 调度模块 / → 客户通知 |
| AIS 轨迹历史 | 无关联（仿真中直接跟踪） |

---

## ML4. 航速建议 (Speed Advisory)

### 问题描述
在给定航段信息、天气条件、时间约束和燃油效率目标的情况下，向船长或自动导航系统推荐最优航速。

### 方法
- 监督学习：预测"历史最优速度"
- 强化学习：在仿真环境中学习速度策略
- 混合模型：物理模型 + ML 校正
- 贝叶斯优化：探索安全速度

### 关键参考文献
- Pedersen et al. (2022-2025) — 基于大数据的航速推荐
- Lindstad et al. (2025) — 燃油效率与航速
- IMO CII 合规相关文献

### 仿真平台映射
| 参数 | 映射 |
|------|------|
| 船舶动力参数 | 仿真船舶属性 |
| 天气/海况 | 环境模块 |
| 时刻表约束 | 调度模块的输出 |
| 燃油价格 | 经济参数 |
| 建议航速输出 | → 船舶控制模块 |

---

## ML5. 异常检测 (Anomaly Detection in Operations)

### 问题描述
使用 AIS 数据和运营日志检测船舶航行和港口操作中的异常行为——包括异常航迹、非法转运、燃油消耗异常、操作故障预测等。

### 模型与方法
| 方法 | 说明 |
|------|------|
| 自编码器 (Autoencoder) | 重构误差 → 异常分数 |
| LSTM 异常检测 | 时序序列中的异常模式 |
| Bi-LSTM + MOO | 多目标检测和分类 |
| 变分自编码器 (VAE) | 概率重构 |
| 孤立森林 (Isolation Forest) | 无监督基线 |
| One-Class SVM | 分类异常 |

### 特征
- AIS 信号: MMSI, 位置, 航速, 航向, 吃水
- 航行行为: 偏离航线、异常停船、航速突变
- 操作行为: 非正常靠港、非正常燃油消耗
- 历史基线: 各船舶/航线/港口的正常模式

### 关键参考文献
- Bille et al. (2025) "Maritime-Anomaly-Detection-AIS-MOO" — GitHub 开源框架
- Zhao et al. (2024) "Unsupervised maritime anomaly detection" *Knowledge-Based Systems*
- Fiorini et al. (2024) "Outlier detection in maritime environments using AIS data" — 阈值 + 重建方法
- Boubacar et al. (2026) "A comprehensive survey of machine learning–based techniques for anomaly detection in ship behavior" *Expert Systems with Applications* — 综述

### 仿真平台映射
| 参数 | 映射 |
|------|------|
| AIS 等效数据 | 仿真引擎生成船舶运动数据 |
| 设备监测数据 | 仿真中附加传感器数据 |
| 运营日志 | 仿真中记录的事件日志 |
| 异常检测模型 | 用于监控仿真运行质量 |
| 正常/异常标签 | 仿真可自动标注（可控环境） |

---

## ML6. 燃油消耗预测 (Fuel Consumption Prediction)

### 问题描述
预测船舶在特定航段或完整航次的燃油消耗量，基于航速、船型、吃水、天气、污底等因素。

### 模型与方法
| 方法 | 说明 |
|------|------|
| 物理模型 (Holtrop-Mennen) | 基于流体力学的理论估算 |
| 数据驱动 ML | LSTM, XGBoost, Random Forest |
| 混合物理-ML | 物理模型残差由 ML 校正 |
| 可解释 AI (SHAP) | 识别影响燃油效率的关键因素 |
| 多源数据融合 | AIS + 气象 + 日志报告 + 机舱数据 |

### 关键特征
- 航速（最重要的特征）
- 船舶排水量/吃水差
- 船体污底/粗糙度（船龄相关）
- 天气条件（风速、风向、浪高、波向）
- 航线/海域特征（浅水效应）
- 发动机功率/转速
- 螺旋桨效率

### 关键参考文献
- Le et al. (2024) "A deep learning method for the prediction of ship fuel consumption" *Engineering Applications of AI*
- Kim et al. (2025-2026) "Estimation and Optimization of Ship Fuel Consumption" — 综述, *Journal of Marine Science and Technology*
- Uyanık et al. (2022) "船舶燃油效率建模的数据融合和机器学习"

### 仿真平台映射
| 参数 | 映射 |
|------|------|
| 船型/尺寸 | 仿真船舶属性 |
| 航速 | 仿真引擎控制变量 |
| 天气/海况 | 仿真环境模块 |
| 船龄/污底系数 | 船舶状态属性 |
| 燃油消耗预测 | → 航速优化 / → 燃油采购模块 |
| 发动机详细参数 | 可简化，只保留关键曲线 |

---

## ML7. 集装箱货运流预测 (Container Cargo Flow Prediction)

### 问题描述
预测港口之间（特别是班轮航线上）的集装箱货流，包括方向、货量、箱型分布（20'/40'/冷藏等）。这是 LSNDP 等上层运筹问题的关键输入。

### 模型与方法
| 方法 | 说明 |
|------|------|
| 图神经网络 (GNN) | 将港口作为节点、OD流作为边 |
| 时空图网络 (ST-GNN) | 同时建模时间和空间依赖 |
| 序列到序列模型 (Seq2Seq) | 多OD对联合预测 |
| 引力模型 + ML 校正 | 经典经济学模型的ML增强 |
| 生成对抗网络 (GAN) | 生成多个可能的未来情景 |

### 特征
- 历史 OD 流量矩阵
- 宏观经济指标（各贸易区）
- 航运费率指数
- 运力供给变化（新航线、停航）
- 重大事件（罢工、运河关闭）
- 贸易政策变化（关税、贸易协定）

### 关键参考文献
- Zhang et al. (2024-2025) — 基于 GNN 的港间货流预测
- Chen et al. (2026) "Application of Large Language Models for Container Throughput Forecasting" — LLM 最新应用
- Tang et al. (2024) "Systemic Modeling and Prediction of Port Container Throughput" *AI*

### 仿真平台映射
| 参数 | 映射 |
|------|------|
| 历史 OD 矩阵 | 仿真历史输入数据 |
| 预测 OD 矩阵 | → LSNDP / 调度 / 部署模块 |
| 箱型分布 | → 积载规划模块 |
| 预测不确定性 | → 鲁棒优化模块 |
| 外部特征数据 | 由数据管道定期更新 |

---

# 第三篇：综合参考与仿真平台架构建议

## 参考综述文献
1. **Meng, Q., Wang, S., & Jonas, H. (2017)** "Optimization in liner shipping" *4OR* — 综合性综述
2. **Christiansen, M., Hellsten, E., Pisinger, D., Sacramento, D., & Vilhelmsen, C. (2020)** "Liner shipping network design" *European Journal of Operational Research* — LSNDP 综述
3. **Psaraftis, H. N., & Kontovas, C. A. (2020)** "Decarbonization of maritime transport" *Transportation Research Part B*
4. **Brouer, B. D., Alvarez, J. F., Plum, C. E. M., Pisinger, D., & Sigurd, M. M. (2014)** "A base integer programming model and benchmark suite for liner shipping network design" *Transportation Science*

## 问题之间的层级关系
```
┌──────────────────────────────────────────┐
│  战略层 (年度/季度决策)                     │
│  ┌─────────┐ ┌─────────┐ ┌───────────┐  │
│  │ LSNDP   │ │ 联盟合作 │ │ 船队部署   │  │
│  │ 网络设计 │ │ 舱位交换 │ │ 船舶配置   │  │
│  └────┬────┘ └────┬────┘ └─────┬─────┘  │
├───────┴───────────┴─────────────┴────────┤
│  战术层 (月度/周度决策)                     │
│  ┌─────────┐ ┌─────────┐ ┌───────────┐  │
│  │ 船期设计 │ │ 空箱调运 │ │ 舱位分配   │  │
│  │ 缓冲时间 │ │ ECR     │ │ 收益管理   │  │
│  └────┬────┘ └────┬────┘ └─────┬─────┘  │
├───────┴───────────┴─────────────┴────────┤
│  运营层 (日/航次决策)                      │
│  ┌─────────┐ ┌─────────┐ ┌───────────┐  │
│  │ 航速优化 │ │ 积载规划 │ │ 燃油加注   │  │
│  │ 排放控制 │ │ 积载    │ │ 加油策略   │  │
│  └────┬────┘ └────┬────┘ └─────┬─────┘  │
│  ┌─────────┐ ┌─────────┐ ┌───────────┐  │
│  │ 干扰恢复 │ │ 船员调度 │ │ 货运路径   │  │
│  │ 韧性管理 │ │ 排班    │ │ 路径选择   │  │
│  └─────────┘ └─────────┘ └───────────┘  │
├──────────────────────────────────────────┤
│  ML 层 (为以上各层提供预测输入)             │
│  ┌─────────┐ ┌─────────┐ ┌───────────┐  │
│  │ 货运量   │ │ 港口延误 │ │ ETA       │  │
│  │ 预测    │ │ 预测     │ │ 预测      │  │
│  ├─────────┤ ├─────────┤ ├───────────┤  │
│  │ 航速    │ │ 异常    │ │ 燃油消耗   │  │
│  │ 建议    │ │ 检测    │ │ 预测      │  │
│  └─────────┘ └─────────┘ └───────────┘  │
└──────────────────────────────────────────┘
```

## 仿真平台推荐参数分类

| 分类 | 说明 | 示例 |
|------|------|------|
| **已知输入 (Inputs)** | 仿真环境已确定的常量 | 港口位置、船舶规格、航线地图、燃油价格 |
| **随机变量 (Random)** | 可设置分布或接入数据源 | 天气、港口延误、需求波动、油价波动 |
| **决策变量 (Decision)** | 由优化/ML模块输出的结果 | 航线、航速、舱位分配、调度决策 |
| **无关联变量 (Ignore)** | 可设为无限大或默认值 | 可设为 0/∞/空 |
| **KPI 输出 (Outputs)** | 优化后计算的结果 | 总成本、碳排量、准点率、设备利用率 |
