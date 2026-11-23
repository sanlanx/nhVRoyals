# 澜海 LANHAI v2.0 · 四层架构

> 参考 Palantir Maven / 动态本体的 **Object–Link–Action–Function** 思路，但不复制其产品、数据或作战能力。LANHAI 仍是公开数据驱动的海警执法辅助决策演示，不构成法律意见或作战系统。

## 1. 总体结构

```text
┌────────────────────────────────────────────────────────────────────┐
│ 04 业务层 Business                                                  │
│  Situation · Threat · Warning · Legal · Cognitive · Plan            │
│  只消费 OntologyPort / 稳定 DTO，不直接读文件                          │
└───────────────────────────────▲────────────────────────────────────┘
                                │ BusinessPort
┌───────────────────────────────┴────────────────────────────────────┐
│ 03 AGENT 管理层 Agent / Skill / Orchestration                       │
│  AgentDefinition · Capability · SkillRegistry · SkillExecutor       │
│  Orchestrator(DAG) · RunStore · Model provider binding               │
│  Skill 只能通过 OntologyPort 调用 action/function                     │
└───────────────────────────────▲────────────────────────────────────┘
                                │ AgentPort / OntologyPort
┌───────────────────────────────┴────────────────────────────────────┐
│ 02 动态本体层 Dynamic Ontology                                      │
│  ObjectType · LinkType · ActionType · FunctionType · BehaviorRule   │
│  schema version · runtime extension · object/link materialization    │
└───────────────────────────────▲────────────────────────────────────┘
                                │ DataPort
┌───────────────────────────────┴────────────────────────────────────┐
│ 01 数据层 Data                                                      │
│  Sources · connectors · normalization · fusion · provenance ·       │
│  validation · freshness · cache · refresh                           │
└────────────────────────────────────────────────────────────────────┘
```

层间依赖只向下：业务层不知道文件在哪，Agent 层不直接读 JSON，本体层不直接发网络请求，数据层不依赖业务判断。

## 2. 层间契约

`lanhai/layers/contracts.py` 定义四个 Protocol：

| 契约 | 方法 | 目的 |
|---|---|---|
| `DataPort` | `snapshot / normalize / sources / validate / version / refresh` | 数据快照、标准化对象流、来源、校验、版本、刷新 |
| `OntologyPort` | `schema / objects / object / graph / execute_action / call_function / evaluate_rules` | 动态对象/关系、动作、函数、规则 |
| `AgentPort` | `agents / skills / orchestrations / run / runs` | 智能体、能力、技能、编排、运行记录 |
| `BusinessPort` | `overview / situation / threats / warnings / legal / cognitive / plans` | 面向页面的稳定业务 DTO |

`ServiceContainer`（`lanhai/layers/container.py`）是唯一组装点，按依赖顺序构造：

```python
data = DataLayer(dataset, store)
ontology = OntologyLayer(data)
agents = AgentLayer(ontology, data, store)
business = BusinessLayer(data, ontology, store)
```

## 3. 数据层

- `Dataset` 是离线/缓存基底；`DataLayer` 统一封装读取、刷新、校验与融合；
- `normalize()` 输出 canonical objects/links，是本体层的唯一输入；
- 对象类型：岛礁、演示舰船、公开参考舰、舰级、事件、国家、海区、法律规则、法律文本、叙事、报道、来源；
- 关系：主张、公开控制、位于、发生地、涉及、邻近、船旗、操作方、舰级、引用、来源、框架、提及；
- 来源状态：LIVE / BUNDLED / CACHE_ONLY / KEY_REQUIRED / SYNTHETIC；
- 数据版本：全部 JSON 的 SHA-256；校验 schema、坐标、引用、来源、UNCLOS PDF 哈希、时效；
- 刷新失败保留缓存并记录错误，不伪造成功。

数据层不做主权判断。OSM 记录只表示公开地名/坐标。

## 4. 动态本体层

### 4.1 五种可注册元素

| 元素 | 示例 | 动态性 |
|---|---|---|
| ObjectType | `feature`, `vessel`, `incident`, `legal_rule` | 可增加属性（`extend_object_type`） |
| LinkType | `claimed_by`, `involves`, `cites`, `frames` | 类型定义可扩展 |
| ActionType | `assess_incident`, `generate_plan`, `refresh_data`, `extend_object_type` | 有输入/输出 schema、角色闸门、handler |
| FunctionType | `situation_summary`, `feature_context`, `warning_scan`, `redteam_review` | 只读、可被 SKILL 调用 |
| BehaviorRule | `BR-001` 争议海域强制措施降级；`BR-002` 军舰豁免 | 声明式表达式，可运行时注册 |

### 4.2 对象—关系映射

```text
feature:F-RENAI ──claimed_by──> country:CHN / PHL / TWN / VNM
feature:F-RENAI ──controlled_by──> country:PHL
feature:F-RENAI ──located_in──> sea_area:SA-NS-C
incident:INC-001 ──located_at──> feature:F-RENAI
incident:INC-001 ──involves──> vessel:V-PCG-01
post:POST-001 ──frames──> narrative:NAR-01
legal_rule:R-TS-07 ──cites──> legal_instrument:UNCLOS
```

关系是公开数据/合成场景的映射，不等于事实裁决。

### 4.3 动态扩展

```http
POST /api/v2/ontology/actions/extend_object_type
X-LANHAI-Role: commander
{"type":"feature","property":"survey_status","dtype":"string"}
```

扩展写入 `lanhai/var/ontology_extensions.json`，schema 版本随内容哈希变化，审计链留痕。

## 5. AGENT 管理层

### 5.1 Agent 定义

`lanhai/config/agents.json` 定义 8 个 Agent：规划、数据、法律、风险、物理、认知、红队、报告。每个 Agent 有：

- provider/model（DeepSeek / 通义千问 / OpenAI / Ollama / rule）；
- role、capabilities；
- 默认技能；
- 运行时 override（`POST /api/v2/agents/{id}/configure`，指挥员）。

无密钥/不可达时自动回退 `RULE`，日志不伪标 `LLM`。

### 5.2 SKILL 能力库

`lanhai/config/skills.json` 定义技能：

```json
{
  "id": "skill.plan",
  "name": "联合方案生成",
  "capability": "plan",
  "kind": "action",
  "target": "generate_plan",
  "agent": "physical",
  "inputs": {"incident_id": "string", "actions": "array?", "options": "object?"},
  "safety": "human_review",
  "requires_role": "staff"
}
```

支持：

- `kind=function`：调用本体只读函数；
- `kind=action`：调用本体动作（写操作有角色闸门）；
- `kind=task`：调用自然语言任务编译器；
- `kind=data`：数据层操作；
- 动态注册：`POST /api/v2/skills`（指挥员）；
- 启用/停用：`POST /api/v2/skills/{id}/enable`；
- 插件目录：`lanhai/config/skills.d/*.json`；
- 来源：builtin / dynamic / plugin。

### 5.3 动态编排

`lanhai/config/orchestrations.json`：

```json
{
  "id": "orch.watch_cycle",
  "nodes": [
    {"id": "threats", "skill": "skill.threat_scan", "agent": "risk"},
    {"id": "legal", "skill": "skill.legal_options", "after": ["threats"],
     "inputs": {"incident_id": "${threats.items.0.id}"}},
    {"id": "plan", "skill": "skill.plan", "after": ["legal"],
     "inputs": {"incident_id": "${threats.items.0.id}"}}
  ]
}
```

`Orchestrator`：

- 校验节点/依赖/环；
- 按依赖拓扑执行，就绪节点可并行（最多 4）；
- 支持 `${node.path}` / `${context.path}` 变量；
- 每步记录 agent/skill/inputs/output/status/duration；
- 运行写入 `orchestration_runs` 表与哈希链审计；
- API：`POST /api/v2/orchestrations/{id}/run`。

内置编排：值班链、岛礁深度画像、自然语言任务编译、法律审查链。

## 6. 业务层

| 服务 | 数据来源 | 输出 |
|---|---|---|
| `SituationService` | 本体函数 `situation_summary` | 态势统计、最高威胁、时效 |
| `ThreatService` | 事件评估 / `assess_incident` | 威胁排序、因子、置信度 |
| `WarningService` | `warning_scan` + 数据时效 | 严重/高/中/提示预警 |
| `LegalService` | 本体法律对象 | 法律文本、27 条规则、禁止事项 |
| `CognitiveService` | 叙事/报道/关联 | 叙事簇、LIVE/DEMO 计数、关联 |
| `PlanService` | `generate_plan` action | 联合方案、审批、导出 |

业务层不直接读取文件；只依赖 `OntologyPort` 与稳定 DTO。

## 7. 弹性、隔离与兼容

- **接口隔离**：Protocol + 容器注入；任何一层可替换实现（如换 PostGIS/Neo4j/消息队列）；
- **版本化**：v2 API 与 v1 兼容；v1 `/api/bootstrap` 仍可用；
- **优雅降级**：数据源失败保留缓存；LLM 失败回退规则；编排单节点失败标记 partial 而不是整体崩溃；
- **并发**：编排就绪节点并行；SQLite WAL；线程安全缓存锁；
- **可观测**：`/api/v2/health`、`/api/v2/architecture`、运行记录、审计链、数据版本；
- **安全**：角色闸门、观察员只读、CSP、同源、无外部 CDN、无密钥入库。

### 7.1 三栏界面与面包屑

前端壳层固定为：

```text
左侧导航（216px） │ 中央工作区（flex） │ 右侧上下文栏（322px）
                   面包屑（34px）
```

- 右栏由原地图内的 `WATCH SUMMARY` 浮层迁移而来，统一承载：选中对象、威胁排序、相关预警、海区态势、数据/系统状态、快速导航、方案/法律快捷动作；
- 中央工作区承载所有业务视图，不再单独维护地图右栏；
- 面包屑根据当前视图与选中对象生成，支持 `总览 / 视图 / 对象` 三级跳转；
- 信息卡统一使用 `data-link-view` / `data-link-hash` / `data-link-vessel` 声明式超链：
  - 四层层卡 → 数据治理 / 本体面板 / Agent 面板 / 业务面板；
  - 对象类型（岛礁、舰船、参考舰、事件、国家、海区、法律规则、法律文本、叙事、报道、来源）→ 对应业务页面；
  - 本体动作/函数、Agent/SKILL、业务服务、接口、运行记录 → 对应工作区或详情抽屉；
  - 总览 KPI、右栏状态/来源、来源登记行 → 数据/事件/预警/法律页面或外部来源；
- 总体态势右栏的“全部对象”选择器覆盖 137 个岛礁/地名、37 艘演示舰船、10 个事件；选择黄岩岛、仁爱礁或任意舰船后，可直接执行聚焦、详情、方案、法律操作；地图点选、表格行、搜索和抽屉操作保持不变；
- URL 同步为 `?view=arch` 等，可直接分享/刷新；
- 窄屏（≤1040px）自动隐藏右栏，中央内容保持可用。

## 8. API 摘要

```text
GET  /api/v2/health
GET  /api/v2/architecture
GET  /api/v2/data/snapshot
GET  /api/v2/data/sources
GET  /api/v2/data/validate
GET  /api/v2/ontology/schema
GET  /api/v2/ontology/objects?type=feature
GET  /api/v2/ontology/objects/{id}
GET  /api/v2/ontology/graph
POST /api/v2/ontology/actions/{id}
POST /api/v2/ontology/functions/{id}
GET  /api/v2/agents
GET  /api/v2/skills
POST /api/v2/skills
POST /api/v2/skills/{id}/enable
POST /api/v2/agents/{id}/configure
GET  /api/v2/orchestrations
POST /api/v2/orchestrations/{id}/run
GET  /api/v2/runs
GET  /api/v2/runs/{id}
GET  /api/v2/business/overview
GET  /api/v2/business/situation
GET  /api/v2/business/threats
GET  /api/v2/business/warnings
GET  /api/v2/business/legal
GET  /api/v2/business/cognitive
GET  /api/v2/business/plans
```

## 9. 如何扩展

### 新增 SKILL

```json
{
  "id": "skill.example",
  "name": "示例技能",
  "capability": "example",
  "kind": "function",
  "target": "situation_summary",
  "agent": "data",
  "inputs": {},
  "safety": "read_only",
  "version": "1.0"
}
```

`POST /api/v2/skills` 或放入 `config/skills.d/`。

### 新增编排

在 `config/orchestrations.json` 增加节点；依赖必须存在且无环。

### 新增本体属性

`POST /api/v2/ontology/actions/extend_object_type`；或修改对象类型定义后重启。

### 切换模型

```powershell
$env:DEEPSEEK_API_KEY = "..."
# 或在页面/API 为单个 Agent 配置 provider
POST /api/v2/agents/planner/configure
{"provider":"deepseek","model":"deepseek-chat"}
```

## 10. 限制

- 数据层仍是演示级 SQLite + 内存缓存；生产应换 PostGIS/Neo4j/对象存储/消息队列；
- 本体关系是公开/合成数据的映射，不构成主权、占有或法律事实认定；
- 规则与 LLM 都不能替代法制审核和人类授权；
- 实时 AIS 未内置；公开新闻可能失败；OSM 只提供地名；
- v2 编排是单机 DAG，不是分布式工作流引擎；生产需要队列、重试、幂等、隔离租户；
- 所有真实执法行动必须由有权机关依法逐案审查。
