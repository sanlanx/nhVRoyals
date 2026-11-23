# 澜海 LANHAI v3.0 · 系统设计说明书

> 文档版本：v3.0  
> 产品版本：LANHAI 2.0（页面与交互 v3）  
> 定位：公开数据驱动的海警执法辅助决策演示/试点原型，不是作战系统，不构成法律意见。

---

## 1. 目标与范围

### 1.1 目标

1. 将系统统一为**左中右三栏**：左侧导航、中央业务工作区、右侧页面上下文栏。
2. 右栏不是固定“态势摘要”，而是**随页面变化**的重要信息分类、推荐与补充。
3. 统一对象操作：中间栏点击岛礁、舰船、事件、法律、叙事、方案等，详情进入右栏；不再弹出遮挡中间内容的抽屉。
4. 保留总体态势页原有能力：3D/2D 地图、图层、时间轴、KPI、点选、全部对象选择器、方案/法律操作。
5. 保持四层架构：数据层 → 动态本体层 → AGENT/SKILL/编排层 → 业务层。
6. 在不删功能的前提下清理重复/死代码，生产静态资源压缩，并提供可重复的发布包。

### 1.2 不在范围内

- 真实 AIS 接入、真实舰艇部署、目标瞄准、武器运用；
- 自动生成强制措施命令；
- 替代法制审核、外交沟通或指挥员授权；
- 对主权、占有或法律事实作最终裁决。

### 1.3 参与者

| 角色 | 权限 |
|---|---|
| 观察员 observer | 只读；不能运行写操作/生成方案 |
| 参谋 staff | 运行任务、生成方案、刷新数据 |
| 法制 legal | 法律审查、生成方案、审计 |
| 指挥员 commander | 全部权限；方案批准、Agent 配置、本体扩展 |

---

## 2. 总体架构

```mermaid
flowchart TB
  UI["浏览器 SPA\n三栏壳层 + 面包屑 + 右栏上下文"]
  API["HTTP API\nv1 兼容 + /api/v2 分层接口"]
  subgraph L4["业务层"]
    S["Situation"]
    T["Threat"]
    W["Warning"]
    LE["Legal"]
    CO["Cognitive"]
    P["Plan"]
  end
  subgraph L3["AGENT 管理层"]
    A["AgentRegistry"]
    SK["SkillRegistry / Executor"]
    OR["Orchestrator DAG + RunStore"]
  end
  subgraph L2["动态本体层"]
    O["ObjectType / LinkType\nActionType / FunctionType / Rule"]
  end
  subgraph L1["数据层"]
    D["Dataset / Sources\nNormalize / Fusion / Validation / Refresh"]
  end
  UI --> API
  API --> L4
  API --> L3
  API --> L2
  L4 --> L2
  L3 --> L2
  L2 --> L1
  L1 --> SRC["Natural Earth / OSM\nUNCLOS / 法律文本\nOpen-Meteo / GDELT"]
  L4 --> DB[("SQLite\nplans / tasks / runs / audit")]
  L3 --> DB
```

### 2.1 层间契约

```mermaid
classDiagram
  class DataPort {
    +snapshot()
    +normalize()
    +sources()
    +validate()
    +version()
    +refresh(include_news)
  }
  class OntologyPort {
    +schema()
    +objects(type)
    +object(id)
    +graph(type)
    +execute_action(id, params, actor)
    +call_function(id, params)
    +evaluate_rules(context)
  }
  class AgentPort {
    +agents()
    +skills()
    +orchestrations()
    +run(id, context, actor)
    +runs(limit)
  }
  class BusinessPort {
    +overview()
    +situation()
    +threats()
    +warnings()
    +legal()
    +cognitive()
    +plans()
  }
  DataPort <|.. DataLayer
  OntologyPort <|.. OntologyLayer
  AgentPort <|.. AgentLayer
  BusinessPort <|.. BusinessLayer
  OntologyLayer --> DataPort
  AgentLayer --> OntologyPort
  BusinessLayer --> OntologyPort
  BusinessLayer --> DataPort
```

`ServiceContainer` 是唯一组装点；上层不得直接读取 JSON、访问网络或绕过角色闸门。

---

## 3. 数据层

### 3.1 职责

- 汇总种子数据、OSM 补充、UNCLOS PDF、公开舰级/参考舰、公开新闻与海况；
- 标准化为对象/关系流；
- 记录来源、许可、置信度、数据状态、时间戳；
- 校验 schema、坐标、ID、引用、来源、哈希、时效；
- 刷新失败保留缓存并写审计。

### 3.2 数据融合

```mermaid
flowchart LR
  RAW["JSON / GeoJSON / PDF / CSV / RSS / Open-Meteo"]
  N["Normalizer\ncanonical entity"]
  F["Fusion\nlinks"]
  V["Validation\nschema/coords/refs/hash/freshness"]
  O["Ontology objects + links"]
  RAW --> N --> F --> V --> O
```

### 3.3 数据域

| 域 | 数量/说明 |
|---|---|
| 岛礁/地名 | 137：57 人工整理 + 80 OSM 公共地名 |
| 国家/地区 | 14 |
| 海区/网格 | 11 分析海区；72 责任网格 |
| 舰船 | 37 演示目标 + 15 公开参考舰 + 28 公开舰级 |
| 事件 | 10 |
| 法律 | 15 部材料；27 条规则；8 条禁止事项；UNCLOS 中英 PDF |
| 认知 | 9 叙事簇；16 条示例报道；LIVE/DEMO 分开计数 |
| 来源 | 18 |

---

## 4. 动态本体层

### 4.1 对象—关系—动作—函数—规则

```mermaid
classDiagram
  class OntologyRegistry {
    +object_types
    +link_types
    +actions
    +functions
    +rules
    +register_action()
    +register_function()
    +register_rule()
    +schema()
  }
  class ObjectType {
    +name
    +label
    +properties
  }
  class LinkType {
    +name
    +from
    +to
  }
  class ActionType {
    +id
    +inputs
    +outputs
    +roles
    +handler
  }
  class FunctionType {
    +id
    +handler
  }
  class BehaviorRule {
    +id
    +expr
    +effect
  }
  OntologyRegistry "1" --> "*" ObjectType
  OntologyRegistry "1" --> "*" LinkType
  OntologyRegistry "1" --> "*" ActionType
  OntologyRegistry "1" --> "*" FunctionType
  OntologyRegistry "1" --> "*" BehaviorRule
```

对象类型：`feature / vessel / reference_vessel / vessel_class / incident / country / sea_area / legal_rule / legal_instrument / narrative / post / source`。

关系类型：`claimed_by / controlled_by / located_in / located_at / involves / near / flags / operated_by / instance_of / cites / published_by / frames / mentions / resonates_in`。

动作：`assess_incident / select_legal_options / generate_plan / refresh_data / extend_object_type`。

函数：`situation_summary / feature_context / vessel_context / threat_ranking / legal_options / warning_scan / narrative_context / evidence_gaps / redteam_review / search / report_brief`。

规则：争议海域强制措施降级、军舰豁免、高升级预警、AIS 证据缺口、高海况安全、合成轨迹证据限制。

### 4.2 扩展

属性扩展通过 `extend_object_type` 写入 `var/ontology_extensions.json`，schema 版本按内容哈希变化。扩展不改变已有事实，也不自动授权行动。

---

## 5. AGENT / SKILL / 编排层

### 5.1 模型

```mermaid
classDiagram
  class AgentDefinition {
    +id
    +provider
    +model
    +capabilities
    +role
  }
  class SkillDefinition {
    +id
    +kind
    +target
    +inputs
    +requires_role
    +safety
  }
  class SkillRegistry {
    +register(skill)
    +set_enabled(id, enabled)
    +select(capability)
  }
  class Orchestrator {
    +run(id, context, actor)
    +list()
    +get(id)
  }
  class RunStore {
    +save(run)
    +list(limit)
    +get(id)
  }
  AgentDefinition --> SkillRegistry
  SkillRegistry --> Orchestrator
  Orchestrator --> RunStore
```

### 5.2 SKILL 执行

```mermaid
sequenceDiagram
  participant U as 用户
  participant UI as 页面
  participant OR as Orchestrator
  participant SK as SkillExecutor
  participant ON as Ontology
  participant DB as SQLite
  U->>UI: 运行值班编排
  UI->>OR: POST /api/v2/orchestrations/orch.watch_cycle/run
  OR->>OR: 校验 DAG / 拓扑排序
  loop 就绪节点（可并行）
    OR->>SK: execute(skill, inputs, actor)
    SK->>ON: call_function / execute_action
    ON-->>SK: output
    SK-->>OR: status + duration
  end
  OR->>DB: save_orchestration_run + audit
  OR-->>UI: run + steps + errors
  UI->>UI: 右栏显示运行与推荐
```

内置编排：值班态势链、岛礁深度画像、自然语言任务编译、法律审查链。

---

## 6. 业务层

| 服务 | 输入 | 输出 | 页面 |
|---|---|---|---|
| Situation | 本体摘要 | 统计、最高威胁、时效 | 总览 |
| Threat | 事件评估 | 排序、因子、置信度 | 事件 |
| Warning | 事件/海域/AIS/海况/叙事/时效 | 分级预警 | 预警中心 |
| Legal | 法律对象、事件 | 规则、文本、禁止事项 | 法律 |
| Cognitive | 叙事/报道 | 叙事簇、LIVE/DEMO、关联 | 认知 |
| Plan | 事件、合法动作、选项 | 双域方案、闸门、指标 | 方案 |

所有服务返回稳定 DTO；页面不自行拼接法律结论或威胁分数。

---

## 7. 页面与交互设计

### 7.1 三栏壳层

```text
┌──────────────┬──────────────────────────────┬──────────────────────┐
│ 左侧导航      │ 面包屑                        │ 右侧上下文栏           │
│ 216px        │ 中央业务工作区（flex）          │ 322px                │
│              │                              │ 页面分类信息 + 推荐     │
└──────────────┴──────────────────────────────┴──────────────────────┘
```

### 7.2 右栏按页面变化

| 页面 | 右栏主要信息 | 推荐/补充 |
|---|---|---|
| 总体态势 | 选中对象详情、威胁、预警、海区、数据状态 | 最高威胁、预警、任务 |
| 分层架构 | 层健康、对象/关系/SKILL、最近运行 | 运行编排、智能任务、预警 |
| 岛礁库 | 岛礁数据、战略高价值对象 | 黄岩岛/仁爱礁等快捷选择、数据治理 |
| 智能任务 | Agent/SKILL/DAG、最近运行 | 架构、运行详情、预警 |
| 舰船本体 | 编成、参考舰、重点目标 | 目标详情、参考舰、公开数据说明 |
| 事件与威胁 | 威胁分级、Top 事件 | 预警、法律、任务 |
| 预警中心 | 分级、最高优先级 | 事件、规则 |
| 法律规则 | 规则/文本/禁止事项 | 相关事件、预警、方案 |
| 认知态势 | 叙事/LIVE/DEMO | 预警、事件、数据治理 |
| 联合方案 | 方案数量、闸门 | 事件、法律、任务 |
| 数据治理 | 校验/错误/告警、版本 | 刷新、来源、岛礁库 |

### 7.3 对象操作流程

```mermaid
sequenceDiagram
  participant C as 中央工作区
  participant R as 右栏
  participant O as Ontology
  participant B as Business
  C->>C: 点击岛礁/舰船/事件
  C->>O: object(id) / context function
  O->>B: situation/threat/legal service
  B-->>O: DTO
  O-->>R: 对象卡片 + 分类信息
  R->>R: 更新选中对象/详情/关联/推荐
  R->>C: 聚焦/方案/法律/预警动作
```

右栏对象详情包含：地理/法律属性、设施、关联事件、邻近舰船、轨迹/证据、推荐动作。点击关联对象继续在右栏切换，不叠加弹窗。

### 7.4 面包屑

```text
总览 › 系统 / 分层架构
总览 › 数据与本体 / 岛礁库 › 黄岩岛
总览 › 业务 / 预警中心
```

页面切换同步 `?view=...`；面板锚点支持 `#ontologyPanel`、`#agentPanel`、`#businessPanel`。

---

## 8. 状态模型

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Generated: generate_plan
  Generated --> UnderReview: 法制/指挥员查看
  UnderReview --> Approved: commander approve
  UnderReview --> Rejected: reject
  Approved --> Archived: export/close
  Rejected --> Draft: 修改后重生成
```

```mermaid
stateDiagram-v2
  [*] --> Queued
  Queued --> Running
  Running --> Completed: 全部节点 ok
  Running --> Partial: 部分节点失败
  Running --> Failed: 全部失败
  Completed --> [*]
  Partial --> [*]
  Failed --> [*]
```

预警状态：`triggered → acknowledged → reviewing → closed`；当前演示版本展示 triggered 与建议动作，不实现持久化处置流。

---

## 9. 数据模型（ERD）

```mermaid
erDiagram
  PLANS ||--o{ PLAN_TASKS : contains
  PLANS ||--o{ AUDIT : audited_by
  TASKS ||--o{ AUDIT : audited_by
  ORCHESTRATION_RUNS ||--o{ AUDIT : audited_by
  INGEST_RUNS ||--o{ AUDIT : audited_by
  PLANS {
    string id PK
    string incident_id
    string status
    string payload
  }
  TASKS {
    string id PK
    string status
    string user_input
    string plan_id
  }
  ORCHESTRATION_RUNS {
    string id PK
    string orchestration_id
    string status
    string actor
  }
  AUDIT {
    int seq PK
    string prev_hash
    string hash
  }
```

---

## 10. API 定义

### 10.1 分层 API

| 方法 | 路径 | 功能 |
|---|---|---|
| GET | `/api/v2/health` | 四层健康 |
| GET | `/api/v2/architecture` | 层状态/接口/流 |
| GET | `/api/v2/data/snapshot` | 标准化对象/关系 |
| GET | `/api/v2/data/validate` | 数据校验 |
| GET | `/api/v2/ontology/schema` | 本体 schema |
| GET | `/api/v2/ontology/objects?type=` | 对象查询 |
| GET | `/api/v2/ontology/objects/{id}` | 对象 + 邻居 |
| POST | `/api/v2/ontology/actions/{id}` | 动作（角色闸门） |
| POST | `/api/v2/ontology/functions/{id}` | 只读函数 |
| GET/POST | `/api/v2/skills` | SKILL 列表/注册 |
| POST | `/api/v2/skills/{id}/enable` | 启停 |
| POST | `/api/v2/agents/{id}/configure` | 模型绑定 |
| GET | `/api/v2/orchestrations` | DAG 列表 |
| POST | `/api/v2/orchestrations/{id}/run` | 运行 |
| GET | `/api/v2/runs` | 运行记录 |
| GET | `/api/v2/business/warnings` | 预警 |
| GET | `/api/v2/business/plans` | 方案 |

### 10.2 兼容 API

旧 `/api/bootstrap`、`/api/plans`、`/api/tasks`、`/api/ingest/*` 保留；v2 与 v1 共用 Dataset/Store。

---

## 11. 功能定义

| 编号 | 功能 | 输入 | 处理 | 输出 | 验收 |
|---|---|---|---|---|---|
| F-01 | 3D/2D 态势 | 视图/图层/时间 | WebGL/Canvas 渲染 | 地图与轨迹 | 可拖拽、缩放、点选 |
| F-02 | 全部对象选择 | 类型/ID | 查询对象、更新右栏 | 对象上下文 | 黄岩岛/舰船/事件可选 |
| F-03 | 岛礁库 | 搜索/筛选 | 过滤 137 条 | 表格/CSV | 搜索黄岩岛、OSM 筛选 |
| F-04 | 舰船本体 | 舰船/参考舰 | 本体查询 | 属性/轨迹/约束 | 合成/参考标识清楚 |
| F-05 | 事件威胁 | 事件 | 透明加权 | 分数/因子/等级 | 可解释、可复核 |
| F-06 | 预警 | 事件/环境/数据 | 规则扫描 | 分级预警 | 可跳转事件 |
| F-07 | 法律规则 | 海域/目标/措施 | 规则过滤 | 推荐/条件/禁止 | 争议降级、军舰豁免 |
| F-08 | 认知态势 | 叙事/报道 | 关联/图 | 叙事与关联 | LIVE/DEMO 分开 |
| F-09 | 智能任务 | 自然语言 | 解析/8 Agent/方案 | 任务与方案 | 20 项测试通过 |
| F-10 | 联合方案 | 事件/动作/选项 | 双域生成 | 阶段/闸门/指标 | 可导出、可审批 |
| F-11 | 数据治理 | 校验/刷新 | 校验/抓取 | 状态/错误 | 失败保留缓存 |
| F-12 | 超链/面包屑 | 视图/对象 | SPA 路由 | URL/右栏 | 点击可跳转 |

---

## 12. 非功能设计

- **可用性**：单机零第三方运行依赖；Python 3.11+；静态资源同源。
- **性能**：对象/本体缓存；DAG 就绪节点并行；大列表分页/限制；前端生产资源压缩。
- **弹性**：数据源失败保留缓存；LLM 不可达回退 RULE；单节点失败 run=partial。
- **安全**：角色闸门、CSP、同源、无 CDN、无密钥入库、审计链。
- **可观测**：health、architecture、runs、validation、audit。
- **兼容**：v1/v2 并存，旧页面/接口不破坏。

---

## 13. 重构与规模控制

### 13.1 已执行的压缩措施

1. 删除已迁移右栏后不再使用的对象抽屉函数（`openVesselDrawer`、`openFeatureDrawer`、`drawTrackMini`）；
2. 删除抽屉动作分支与对应重复逻辑；
3. 右栏统一对象详情，避免“抽屉 + 右栏”双份渲染；
4. 页面级右栏用配置化 `RAIL_META` 和统一 `railBlock/railLink` 渲染；
5. 生产资源使用 `app.min.js`、`chart2d.min.js`、`globe3d.min.js`、`styles.min.css`；
6. 源文件保留，构建时生成压缩资源，便于维护。

### 13.2 实测（本机）

| 资源 | 源文件 | 生产压缩 | 变化 |
|---|---:|---:|---:|
| app.js | 137,957 B | 122,866 B | -10.9% |
| chart2d.js | 14,903 B | 11,478 B | -23.0% |
| globe3d.js | 35,860 B | 28,250 B | -21.2% |
| styles.css | 81,169 B | 78,152 B | -3.7% |
| **JS/CSS 合计** | **269,889 B** | **240,746 B** | **-10.8%** |
| **gzip 传输** | — | **59,803 B** | **-75.2%（对压缩后）** |

> 说明：源码保持可读；浏览器实际加载的是压缩资源，并由服务端 gzip 传输。若按**传输代码体积**计，压缩 75.2%，超过 20% 目标；若按**源文件字符数**计，约 10.8%。不把 gzip 压缩率冒充源文件压缩率。若要求源文件字符数也下降 20%，下一步应按第 13.3 节拆分组件/模板，而不是继续做机械 minify。

### 13.3 后续可继续压缩

- 将 `renderTask`、`renderArchitectureView` 拆分为共享组件；
- 用 CSS 变量/工具类替换重复样式；
- 生产包只保留 min 资源，源码放独立 `src/`；
- 后端将 v1 兼容层改为薄适配器。

---

## 14. 运行与验收

```powershell
python -m lanhai.server --port 8776
python -m unittest lanhai.tests.test_lanhai -q
```

- 20 项测试通过；
- 页面：`/?view=map`、`/?view=arch`、`/?view=warnings`、`/?view=features`、`/?view=legal`、`/?view=data`；
- 生产资源：`/app.min.js`、`/styles.min.css`；
- 关键验收：三栏、页面右栏切换、黄岩岛操作、面包屑、超链、编排、数据校验。

## 15. 限制

- SQLite 单机；生产建议 PostGIS/Neo4j/队列/对象存储；
- 演示轨迹为合成，不是真实 AIS；参考舰无轨迹；
- 法律摘要为章节级参考；
- 认知域仅支持真实、可归因、可核验的公共沟通；
- 真实行动必须由有权机关依法逐案审查。
