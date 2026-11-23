# 澜海 LANHAI · 南海海警联合执法辅助决策系统

> **v2.0.0 · FOUR-LAYER ARCHITECTURE · PUBLIC DATA · SYNTHETIC SCENARIO · HUMAN-IN-THE-LOOP**
>
> 可运行、可离线部署的技术演示原型：3D/2D WebGIS、岛礁与舰船本体、公开法律规则、海况与公开新闻接入、事件—叙事关联、自然语言多智能体任务，以及“物理域执法 × 认知域公共沟通”的联合方案生成。
>
> **边界**：不是作战系统，不是执法指挥系统，不构成法律意见。演示舰艇的舷号、MMSI、呼号、轨迹、事件与叙事为合成或明确标注的公开示例；公开参考舰不含轨迹或部署信息。不得据此对真实船舶、人员或设施采取行动。真实行动必须由有权机关依照法律、比例原则与人道原则逐案审查。

![LANHAI 3D 态势总览](docs/assets/overview.png)

---

## 1. 快速启动

仅需 Python 3.11+，无需 pip/npm：

```bash
cd <本目录的上一级>
python -m lanhai.server --port 8776
```

打开：

- 控制台：<http://127.0.0.1:8776/>
- 3D 态势：<http://127.0.0.1:8776/?view=map>
- 2D 战术图：<http://127.0.0.1:8776/?view=map&map=2d>
- 分层架构：<http://127.0.0.1:8776/?view=arch>
- 预警中心：<http://127.0.0.1:8776/?view=warnings>
- 岛礁库：<http://127.0.0.1:8776/?view=features>
- 智能任务：<http://127.0.0.1:8776/?view=task>
- 舰船本体：<http://127.0.0.1:8776/?view=vessels>
- 公开参考舰：<http://127.0.0.1:8776/?view=vessels&vessel=reference>
- 事件威胁：<http://127.0.0.1:8776/?view=incidents>
- 法律规则：<http://127.0.0.1:8776/?view=legal>
- 认知态势：<http://127.0.0.1:8776/?view=cognitive>
- 联合方案：<http://127.0.0.1:8776/?view=plans>
- 数据治理：<http://127.0.0.1:8776/?view=data>
- 健康检查：<http://127.0.0.1:8776/api/health>

Windows 常驻：

```powershell
.\lanhai\deploy\start.ps1
.\lanhai\deploy\status.ps1
.\lanhai\deploy\stop.ps1
```

如系统找不到 Python，可设置：

```powershell
$env:LANHAI_PYTHON = "C:\path\to\python.exe"
```

Docker：

```bash
docker build -f lanhai/Dockerfile -t lanhai-demo .
docker run --rm -p 8776:8776 -v lanhai-var:/app/lanhai/var lanhai-demo
# 或
docker compose -f lanhai/deploy/docker-compose.yml up -d --build
```

---

## 2. 交付内容

| 模块 | 实际内容 |
|---|---|
| 3D WebGIS | 自研 WebGL 地球；离线 Natural Earth 1:5000万全球 + 1:1000万南海区域海岸线；海区、岛礁、舰船、轨迹、12/24/200 海里主张环、责任网格、浪向 |
| 三栏布局 | 左侧导航 / 中央工作区 / 右侧上下文栏；右栏固定呈现选中对象、威胁排序、相关预警、海区态势、数据与系统状态、快速导航；顶部面包屑可跨页面跳转 |
| 信息超链 | 架构页的层卡、对象类型（岛礁/舰船/事件/法律…）、动作/函数、Agent/SKILL、业务服务、接口、运行记录，以及总览 KPI、右栏状态、来源行均可点击跳转或打开详情 |
| 全部对象操作 | 总体态势右栏提供全部对象选择器（137 岛礁/地名 + 37 演示舰船 + 10 事件），可直接选择黄岩岛、仁爱礁、任意舰船/事件，并执行聚焦、详情、方案、法律操作；地图点选与表格行点击保持原功能 |
| 2D 战术图 | Canvas 离线海图，拖拽/缩放/点选，与 3D 共用同一数据与选择状态 |
| 海区划分 | 11 个分析海区 + 72 个 2° 责任网格 + 岛礁主张环（分析图层，非主权边界） |
| 国家/地区 | 14 个：中国、越南、菲律宾、马来西亚、文莱、印度尼西亚、台湾地区、新加坡、泰国、柬埔寨、老挝、美国、日本、澳大利亚 |
| 岛礁本体 | **57 个人工整理**岛礁/礁体 + **80 个 OSM 公共地名补充**，共 137 条；curated 记录含主张方、公开实际控制方、公开设施、UNCLOS 法律属性、来源与置信度；OSM 记录只含地理名称/坐标，不推断主权或占有；新增可搜索/筛选/导出 CSV 的岛礁库 |
| 舰船本体 | 28 个公开舰级参考 + 37 个演示目标 + 15 个公开命名参考舰（3901、9701、WMSL-750 等）；演示目标含 49 点/24h 合成轨迹；参考舰不含轨迹/部署 |
| 法律 | 15 部公开法律/公约/宣言/裁决材料；27 条行动规则；8 条禁止事项；UNCLOS 中英文本地 PDF；章节级引用 |
| 认知 | 9 个叙事簇、16 条示例报道、实体—叙事图、共现与语调关联、公共沟通草案与护栏 |
| 双域方案 | 7 个阶段、18+ 任务、物理/认知配对、4 道决策闸门、6 个融合机制、6 项效果指标、协同指数 |
| 智能任务 | 自然语言工作台；8 个智能体（规划/数据/法律/风险/物理/认知/红队/报告）；不同 Agent 可绑不同 OpenAI-compatible 模型，无密钥自动回退规则引擎 |
| 数据校验 | schema/坐标/引用/来源 ID/UNCLOS SHA-256/时效检查；数据版本哈希；海况与新闻 LIVE/DEMO 计数；一键刷新与错误留痕 |
| 数据治理 | 18 个来源登记、实时海况、GDELT/RSS 新闻、SHA-256 哈希链审计、采集记录、角色权限 |
| 部署 | Windows 启停、Dockerfile、Compose、健康检查、无外部运行依赖 |

---

## 3. 界面

| 3D 海区态势 | 2D 战术图 |
|---|---|
| ![](docs/assets/overview.png) | ![](docs/assets/chart2d.png) |

| 四层架构运行平面 | 预警中心 |
|---|---|
| ![](docs/assets/architecture.png) | ![](docs/assets/warnings.png) |

| 岛礁库 | 舰船本体库 |
|---|---|
| ![](docs/assets/feature-library.png) | ![](docs/assets/vessels.png) |

| 公开参考舰 | 事件与威胁 |
|---|---|
| ![](docs/assets/reference-vessels.png) | ![](docs/assets/incidents.png) |

| 法律规则 | 认知态势 |
|---|---|
| ![](docs/assets/legal.png) | ![](docs/assets/cognitive.png) |

| 联合方案 | 数据治理 |
|---|---|
| ![](docs/assets/plans.png) | ![](docs/assets/data.png) |

| 智能任务工作台 | 岛礁详情 |
|---|---|
| ![](docs/assets/task-workbench.png) | ![](docs/assets/feature-drawer.png) |

---

## 4. 四层架构（v2.0）

```text
业务层     Situation · Threat · Warning · Legal · Cognitive · Plan
              ▲ BusinessPort
AGENT 层   AgentDefinition · Capability · SkillRegistry · SkillExecutor
           Orchestrator(DAG) · RunStore · Model provider binding
              ▲ AgentPort / OntologyPort
本体层     ObjectType · LinkType · ActionType · FunctionType · BehaviorRule
           schema version · runtime extension · objects/links materialization
              ▲ DataPort
数据层     Sources · connectors · normalization · fusion · provenance
           validation · freshness · cache · refresh
```

- **数据层**：`DataLayer` 统一快照、标准化、来源、校验、版本与刷新；输出 canonical objects/links；
- **动态本体层**：`OntologyLayer` 提供 12 类对象、14 类关系、5 个动作、11 个函数、6 条声明式规则；属性可运行时扩展；
- **AGENT 管理层**：8 个 Agent、15 个 SKILL、4 个内置编排；SKILL 可动态注册/启停，只能通过本体函数/动作调用；DAG 编排支持并行就绪节点与运行留档；
- **业务层**：态势、威胁、预警、法律、认知、方案六个服务，只消费本体 DTO；
- **隔离**：`DataPort / OntologyPort / AgentPort / BusinessPort` 四个 Protocol；`ServiceContainer` 唯一组装点；
- **兼容**：v2 `/api/v2/*` 与旧 `/api/*` 并存，旧前端页面继续可用。

完整设计、扩展方式和限制见 [ARCHITECTURE.md](docs/ARCHITECTURE.md)；UML、功能定义、状态机、ERD 与验收标准见 [DESIGN.md](docs/DESIGN.md)。

### 4.1 运行时（旧版兼容视图）

```text
┌───────────────────────── 浏览器（无外部 CDN） ─────────────────────────┐
│ index.html · styles.min.css · app.min.js（源文件保留）                  │
│  ├─ globe3d.min.js  自研 WebGL 地球：双分辨率矢量纹理/点精灵/轨迹/环带   │
│  ├─ chart2d.min.js  Canvas 战术图：拖拽缩放/点选/网格/浪向               │
│  └─ 视图：态势/岛礁/智能任务/舰船/事件/法律/认知/方案/数据治理/抽屉     │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │ HTTP / JSON，同源，CSP
┌──────────────────────────────▼──────────────────────────────────────────┐
│ Python 3.12 标准库 HTTP 服务（零第三方依赖）                             │
│  server.py   REST、静态资源、角色权限、安全响应头                        │
│  core.py     数据装配、派生对象、图谱、关联、bootstrap                   │
│  geo.py      大圆距离、方位、插值、多边形、海域分类、网格                │
│  tracks.py   确定性合成轨迹与时间插值                                    │
│  risk.py     透明加权威胁/升级/叙事压力评估                              │
│  legal.py    海域—目标—威胁—规则匹配；军事豁免/争议降级                  │
│  plan.py     物理域×认知域方案、阶段、闸门、效果指标                     │
│  agents.py   任务解析、8 Agent 编排、模型绑定、规则回退、任务留档        │
│  ingest.py   Open-Meteo、GDELT/RSS、CSV/JSON 轨迹导入                    │
│  validation.py  schema/坐标/引用/哈希/时效校验                           │
│  refresh.py  一键刷新与数据状态                                          │
│  store.py    SQLite（方案/任务/采集/设置）+ SHA-256 哈希链审计            │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │
          ┌────────────────────┴─────────────────────┐
          │ 离线数据                                 │ 可选实时
          │ Natural Earth 50m/10m                    │ Open-Meteo Marine
          │ OSM 公共地名补充                          │ GDELT DOC / Google News RSS
          │ 公开法律 PDF + 章节摘要                   │ AIS CSV/JSON（需授权）
          │ 公开舰级 + 公开参考舰 + 合成编成          │ 社交平台公开接口（需合规）
          └──────────────────────────────────────────┘
```

### 目录

```text
lanhai/
  __init__.py  __main__.py  config.py
  server.py  core.py  geo.py  tracks.py  risk.py  legal.py  plan.py  agents.py
  ingest.py  validation.py  refresh.py  store.py
  layers/                 四层架构：data / ontology / agent / business / container
  config/agents.json        Agent ↔ provider/model 绑定
  config/skills.json        SKILL 能力库（动态可扩展）
  config/orchestrations.json DAG 编排定义
  data/                     种子数据、OSM 补充、公开参考舰、UNCLOS 文档登记
  static/
    index.html  styles.css  app.js  globe3d.js  chart2d.js
    geo/world.json  geo/region.json
    docs/unclos_e.pdf  docs/unclos_c.pdf
  var/                      SQLite、日志、实时缓存、data_status.json
  tests/test_lanhai.py      20 项单元 + HTTP 集成测试
  deploy/                   Windows 启停、Docker
  docs/                     AGENTS.md、DATA-AND-LIMITS.md、截图
tools/
  prepare_geo.py  seed_geo.py  seed_fleet.py  seed_reference.py
  seed_knowledge.py  fetch_legal_docs.py  enrich_osm.py
```

---

## 5. 关键设计

### 5.1 12 / 24 / 200 海里

| 距离 | 岛屿（island_full） | 岩礁（rock_12_24） | 低潮高地/人工设施 |
|---|---|---|---|
| 0–12 nm | 领海 `territorial` | 领海 | 争议邻近 `disputed`（不当然产生领海） |
| 12–24 nm | 毗连区 `contiguous` | 毗连区 | 争议邻近 |
| 24–200 nm | 专属经济区 `eez` | 公海 | 主张性 EEZ `eez_claim` |
| >200 nm | 公海 | 公海 | 公海 |

系统同时显示“主张环”和“法律属性提示”。**主张环不是划界结果，也不代表系统裁定主权。** 对低潮高地、人工设施和争议海域，强制措施默认降级为监视、取证、喊话与外交沟通。

### 5.2 可解释威胁评分

```text
score = 海域敏感度(24) + 目标类型(20) + 行为异常(30) + 距离(16)
      + 证据(8) + 历史(10) + 叙事压力(6) + 海况(4) → 上限 100
```

输出分数、等级、置信度、升级风险、叙事压力、因子贡献、关联报道、法律海域、方法说明与限制。评分只用于排序和提示，**不是敌意预测，也不是武力授权**。

### 5.3 法律规则与人类闸门

- 军舰：不得登临、扣押、驱离；只提供监视、CUES、救助、污染处置与认知行动；
- 争议海域：强制措施标为“条件适用”，默认优先监视/取证/热线；
- 外方政府执法船：强制措施标为“条件适用”，提示对等升级；
- 所有强制措施要求法制审核 + 指挥员/上级授权；
- 8 条禁止事项：致命武力、撞击、集体惩罚、针对记者、虚假信息、隐蔽账号等。

### 5.4 双域联合方案

六个耦合机制：证据先行、同钟同步、单一事实卡、反馈回路、法律闸门、降级阶梯。输出阶段、任务、责任人、时间窗、证据、法律依据、成功标准、决策闸门、约束、情报缺口、效果指标与协同指数。

> 协同指数是辅助比较值，**不是胜率**，也不是行动授权。

### 5.5 认知域边界

只支持真实、可归因、可核验的公共沟通：使用公开事实/原始影像；不使用虚假账号、机器人放大、定向骚扰、隐私泄露；并列呈现各方立场；发现错误公开更正；邀请第三方观察。这不是“舆论战”工具。

### 5.6 智能任务与多智能体

```text
自然语言需求
  → 规划（目标/对象/约束/时间窗/澄清问题）
  → 数据核验 → 法律审查 → 风险研判
  → 物理域编组 → 认知域配对 → 红队审查 → 报告
  → 可编辑联合方案（Markdown / JSON）
```

- 规则引擎决定行动；LLM 只提供语言、假设、摘要与审校建议；
- `lanhai/config/agents.json` 可为 8 个 Agent 分别绑定 DeepSeek、通义千问、OpenAI、Ollama 或任意 OpenAI-compatible 服务；
- 没有 API Key / 本地模型不可达时自动回退规则引擎，日志显示 `RULE`，不伪造 LLM 调用；
- 任务输入、解析结果、Agent 日志、红队问题、方案与模型绑定写入 SQLite 审计链；
- 观察员只读；任务运行需参谋/法制/指挥员角色。

配置见 [docs/AGENTS.md](docs/AGENTS.md)。

---

## 6. 数据来源、校验与边界

### 6.1 已内置

- Natural Earth 1:5000万全球、1:1000万区域陆地/国家线/礁体（Public Domain）；
- OpenStreetMap 公共地名补充（ODbL；仅名称/坐标，不推断主权/占有）；
- UNCLOS 中英文本地 PDF + 章节摘要；中国海警法、领海及毗连区法、专属经济区和大陆架法、渔业法、海上交通安全法、海洋环境保护法章节级要点；IMO 公约、DOC、CUES、2016 仲裁案双方立场；
- 公开舰级近似参数 + 15 个公开命名参考舰；
- 合成舰艇编成、轨迹、事件与叙事（全部标注 `SYNTHETIC`）。

### 6.2 可选实时

- Open-Meteo Marine：浪高、浪向、周期、海表温度（无需密钥）；
- GDELT DOC / Google News RSS：公开新闻标题与链接（无需密钥；可能被限流）；
- AIS：真实 AIS 需要 MarineTraffic / Global Fishing Watch / AISStream 等授权；系统提供 CSV/JSON 导入，不内置真实 AIS；
- 社交媒体：当前为合成帖文；真实接入需平台条款、隐私与伦理审查。

> “真实、准确、完整”在本演示中的含义：地理/法律文本可溯源；海况/新闻可选实时；舰艇身份与轨迹明确标注为合成/公开参考；所有数据带来源、置信度与限制。系统不会把演示轨迹伪装成真实 AIS。

### 6.3 导入轨迹

```http
POST /api/ingest/track
X-LANHAI-Role: staff
Content-Type: application/json

{"vessel_id":"V-CCG-01","points":[
  {"ts":"2026-11-06T10:00:00+08:00","lat":9.8,"lon":115.7,"sog_kn":12,"cog_deg":45,"ais":true}
]}
```

CSV：`ts,lat,lon,sog,cog,ais`，走 `/api/ingest/csv`。详见 [docs/DATA-AND-LIMITS.md](docs/DATA-AND-LIMITS.md)。

### 6.4 数据版本、校验与刷新

- 每个数据集版本由所有 JSON 数据文件的 SHA-256 计算，显示在数据治理页；
- 校验 schema、坐标范围、重复 ID、岛礁/舰船引用、来源 ID、置信度、UNCLOS 本地文件 SHA-256；
- 海况超过 12 小时未更新、新闻超过 72 小时或全部为合成示例时，会显示 `warning/info`，不伪造“最新”；
- 数据治理页提供“校验数据”“刷新海况”“抓取新闻”“一键更新全部”；
- 刷新失败会保留缓存、记录错误并写审计链；LIVE / DEMO 新闻数量分别显示；
- 岛礁库可搜索、按人工整理/OSM 筛选并导出 CSV；舰船页可导出演示编成 + 公开参考舰 JSON。

---

## 7. API

### 7.1 v2 分层 API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v2/health` | 四层健康摘要 |
| GET | `/api/v2/architecture` | 层状态、接口、数据流 |
| GET | `/api/v2/data/snapshot` | 标准化对象/关系流 |
| GET | `/api/v2/data/sources` | 来源与新鲜度 |
| GET | `/api/v2/data/validate` | 数据校验 |
| GET | `/api/v2/ontology/schema` | 对象/关系/动作/函数/规则 |
| GET | `/api/v2/ontology/objects?type=feature` | 对象查询 |
| GET | `/api/v2/ontology/objects/{id}` | 对象与邻居 |
| GET | `/api/v2/ontology/graph` | 本体图 |
| POST | `/api/v2/ontology/actions/{id}` | 执行本体动作（角色闸门） |
| POST | `/api/v2/ontology/functions/{id}` | 调用只读函数 |
| GET | `/api/v2/agents` | Agent、provider、能力 |
| GET / POST | `/api/v2/skills` | SKILL 列表 / 动态注册 |
| POST | `/api/v2/skills/{id}/enable` | 启用/停用 SKILL |
| POST | `/api/v2/agents/{id}/configure` | 绑定 provider/model（指挥员） |
| GET | `/api/v2/orchestrations` | 编排定义 |
| POST | `/api/v2/orchestrations/{id}/run` | 运行 DAG 编排 |
| GET | `/api/v2/runs` / `/api/v2/runs/{id}` | 运行记录/详情 |
| GET | `/api/v2/business/situation` | 态势服务 |
| GET | `/api/v2/business/threats` | 威胁服务 |
| GET | `/api/v2/business/warnings` | 预警服务 |
| GET | `/api/v2/business/legal` | 法律服务 |
| GET | `/api/v2/business/cognitive` | 认知服务 |
| GET | `/api/v2/business/plans` | 方案服务 |

### 7.2 兼容 API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康、版本、审计链、计数 |
| GET | `/api/data/status` | 数据版本、校验、海况/新闻时效 |
| GET | `/api/data/validate` | 运行 schema/坐标/引用/哈希校验 |
| POST | `/api/data/refresh` | 一键刷新海况与公开新闻（失败保留缓存并记录） |
| GET | `/api/bootstrap` | 全量数据 |
| GET | `/api/features` / `/api/features/{id}` | 岛礁与邻近舰船/事件 |
| GET | `/api/export/features.csv` | 岛礁/地名 CSV |
| GET | `/api/vessels` / `/api/vessels/{id}` | 演示舰船本体 + 轨迹 |
| GET | `/api/reference-vessels` | 公开命名参考舰 |
| GET | `/api/export/vessels.csv` | 演示舰船 CSV |
| GET | `/api/incidents` / `/api/incidents/{id}` | 事件 + 评估 + 法律选项 |
| POST | `/api/assess` | 重新评估 |
| GET | `/api/legal` / `/api/legal/rules?zone=` | 法律文本、规则、本地全文 |
| GET | `/api/cognitive` | 叙事、帖文、图、关联 |
| GET | `/api/agents` | Agent 绑定、provider 状态、LLM 可用性 |
| POST | `/api/tasks/parse` | 只解析自然语言任务 |
| POST | `/api/tasks` | 运行 8-Agent 任务并生成方案 |
| GET | `/api/tasks` / `/api/tasks/{id}` | 任务历史/详情 |
| POST | `/api/plans` | 生成联合方案 |
| GET | `/api/plans` / `/api/plans/{id}` | 方案列表/详情 |
| POST | `/api/plans/{id}/decision` | 批准/驳回（仅指挥员） |
| GET | `/api/plans/{id}.md` | Markdown 导出 |
| GET | `/api/export/plans/{id}.json` | JSON 导出 |
| POST | `/api/ingest/weather` | 刷新海况 |
| POST | `/api/ingest/news` | 抓取公开新闻 |
| POST | `/api/ingest/track` / `/api/ingest/csv` | 导入轨迹 |
| GET | `/api/audit` / `/api/audit/verify` | 哈希链审计/校验 |
| GET | `/api/search?q=` | 全库搜索 |

角色：`observer`（只读）、`staff`、`legal`、`commander`，通过 `X-LANHAI-Role` 头或请求体 `role`。服务端强制校验；未带角色默认只读。

---

## 8. 测试与验收

```powershell
python -m unittest lanhai.tests.test_lanhai -v
```

覆盖：大圆距离、海域分类、岛礁环带、137 条岛礁数据、49 点轨迹、威胁边界、军舰无强制措施、双域方案、责任网格、参考舰、OSM 数据、Agent 解析/运行/模型绑定、HTTP 健康/全量/评估/方案/批准权限/审计链、数据校验与 CSV 导出。

验收：

- [x] `python -m lanhai.server` 直接运行，无需 pip/npm；
- [x] 3D WebGL + 2D Canvas 离线渲染；
- [x] 137 岛礁/地名、14 国家/地区、11 海区、72 网格、37 演示舰船 + 15 参考舰、28 舰级、10 事件；
- [x] 舰船本体 + 24h 轨迹 + 回放 + CSV/JSON 导入；
- [x] 12/24/200 海里主张环与法律属性；
- [x] 15 部法律材料 + 27 条规则 + 8 条禁止事项 + UNCLOS 本地 PDF；
- [x] 实时海况 + 公开新闻 + 失败降级；
- [x] 数据版本、schema/坐标/引用/哈希/时效校验 + 一键刷新；
- [x] 岛礁库搜索/筛选/CSV 导出；
- [x] 事件—实体—叙事图 + 关联；
- [x] 自然语言 8-Agent 任务 + 个性化约束 + 任务历史；
- [x] 不同 Agent 可绑不同 OpenAI-compatible 模型，无密钥规则回退；
- [x] 物理/认知双域方案 + 闸门/指标 + Markdown/JSON 导出；
- [x] SHA-256 审计链 + 角色权限 + 观察员只读；
- [x] Windows 启停、Docker、健康检查；
- [x] 20 项测试通过（含四层契约、本体动作、SKILL、DAG 编排、预警服务）。

---

## 9. 数据重建

```bash
python tools/prepare_geo.py        # Natural Earth → lanhai/static/geo/*.json
python tools/seed_geo.py           # 国家/岛礁/海区
python tools/seed_fleet.py         # 舰级/演示编成/事件
python tools/seed_reference.py     # 15 个公开命名参考舰
python tools/seed_knowledge.py     # 法律/叙事/来源/海况
python tools/fetch_legal_docs.py   # 登记 UNCLOS 中英文本地 PDF + SHA-256
python tools/enrich_osm.py         # 80 条 OSM 公共地名补充
```

`tools/prepare_geo.py` 需要 Natural Earth GeoJSON；仓库已包含处理后的结果。`enrich_osm.py` 需要 `lanhai/data/osm_raw.json`（Overpass 抓取结果），仓库已包含。

---

## 10. 已知限制

- 岛礁坐标约 0.01–0.05° 精度，不能用于精确划界或航行；
- 海区/网格是分析图层，不是主权边界；
- 37 个演示目标与轨迹为合成；15 个公开参考舰无轨迹/部署；
- 威胁评分是透明启发式，未用真实事件校准；
- 新闻只取标题/链接，语调未自动判定；社交媒体为合成示例；GDELT 可能限流；
- 法律摘要为章节级参考，具体条文以官方文本为准；争议海域行动须逐案审查；
- 默认环境没有云端 API Key / 本地 Ollama，8 个 Agent 显示 `RULE`；配置后才会标记 `LLM`；
- LLM 辅助文本需人工审校，尤其是法律结论、数字与行动动词；
- 演示环境为单机 SQLite，未实现多用户登录/加密/高可用集群。

---

## 11. 引用与许可

- Natural Earth：Public Domain，<https://www.naturalearthdata.com/>
- OpenStreetMap：ODbL 1.0，<https://www.openstreetmap.org/>
- UNCLOS：联合国 DOALOS，<https://www.un.org/depts/los/>
- 中国法律：国家法律法规数据库，<https://flk.npc.gov.cn/>
- IMO：<https://www.imo.org/>
- Open-Meteo：<https://open-meteo.com/>
- GDELT：<https://www.gdeltproject.org/>

> 本系统是公开数据驱动的演示原型，不是作战系统，不构成法律意见，不应用于真实执法、军事或影响行动。
