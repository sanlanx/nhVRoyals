# 数据接入、来源与合规边界

## 1. 数据分层

| 层 | 内容 | 状态 | 可追溯性 |
|---|---|---|---|
| 地理底图 | Natural Earth 50m 全球陆地、10m 南海区域陆地/国家线/礁体 | 已内置（Public Domain） | 原始 GeoJSON + `tools/prepare_geo.py` |
| 公共地名补充 | OpenStreetMap 岛礁/礁体名称与坐标（80 条） | 已内置（ODbL） | `S-OSM`；仅名称/坐标，不推断主权/占有 |
| 法律 | UNCLOS 中英文本地 PDF + 中国法律/IMO/DOC/CUES/2016 仲裁案章节级摘要 | 已内置（公开文本） | 官方链接 + 本地 SHA-256 登记 |
| 舰级 | 公开防务资料/造船厂/政府发布的近似参数 | 已内置（公开资料） | `S-CLASS` / `S-PUBLIC` |
| 公开参考舰 | 15 个公开命名舰（3901、9701、WMSL-750 等） | 公开参考，无轨迹 | `S-PUBLIC` / `S-CLASS` |
| 舰艇编成与轨迹 | 37 艘演示目标，49 点/24h | **合成** | `S-DEMO`，`synthetic: true` |
| 事件与叙事 | 10 个合成事件、9 个叙事簇、16 条示例帖文 | **合成/公开示例** | `S-DEMO` / `S-OSINT` |
| 海况 | Open-Meteo Marine | 可选实时/缓存 | `S-WEATHER`，抓取时间与错误记录 |
| 新闻 | GDELT DOC + Google News RSS（标题/链接） | 可选实时/缓存 | `S-GDELT`，原始 URL |
| AIS | MarineTraffic / GFW / AISStream 等 | 需授权 | 通过 CSV/JSON 导入 |
| 社交媒体 | 平台公开接口 | 需合规接入 | 当前为合成示例 |

### 1.1 数据校验、版本与刷新

- `validation.py` 检查 schema、坐标范围、重复 ID、岛礁/舰船引用、来源 ID、置信度、UNCLOS 本地文件 SHA-256；
- `dataset_version()` 对所有 JSON 数据文件计算 SHA-256，数据治理页显示版本号；
- 海况 >12 小时、新闻 >72 小时或全部为合成示例时显示 warning/info；
- `POST /api/data/refresh` 刷新 Open-Meteo 与公开新闻；失败保留缓存、记录错误、写审计链；
- `GET /api/data/status`、`GET /api/data/validate`、`GET /api/data/version` 可查询状态；
- LIVE / DEMO 新闻数量分开显示，不把合成示例标成实时；
- 这些检查只能证明“本地数据自洽、可溯源、未过期”，不能证明第三方来源的政治中立或法律权威。

## 2. 真实 AIS / 舰艇轨迹

本演示**不内置真实 AIS**，原因：

1. 真实 AIS 通常受商业许可、研究许可或平台条款约束；
2. AIS 可关闭、伪造或延迟，不能单独作为执法依据；
3. 真实舰艇部署与轨迹属于敏感信息，演示系统不应伪装拥有。

### 2.1 JSON 轨迹导入

```http
POST /api/ingest/track
X-LANHAI-Role: staff
Content-Type: application/json

{
  "vessel_id": "V-CCG-01",
  "points": [
    {"ts": "2026-11-06T10:00:00+08:00", "lat": 9.80, "lon": 115.70,
     "sog_kn": 12.0, "cog_deg": 45.0, "nav_status": "underway",
     "ais": true, "source": "AIS-VENDOR"}
  ]
}
```

### 2.2 CSV 导入

```http
POST /api/ingest/csv
X-LANHAI-Role: staff
Content-Type: application/json

{"vessel_id":"V-CCG-01","csv":"ts,lat,lon,sog,cog,ais\n2026-11-06T10:00:00+08:00,9.80,115.70,12,45,true"}
```

字段：`ts,lat,lon,sog,cog,ais`。导入后重算当前位置、最近岛礁、海域分类、事件评估、法律选项与叙事关联，并写入审计链。

> 生产环境应使用消息队列、去重、坐标校验与船旗/MMSI 核验；不要直接写演示 SQLite。

## 3. 新闻与社交媒体

`POST /api/ingest/news` 依次尝试：

1. GDELT 2.0 DOC API（`artlist`）；
2. Google News RSS。

只抓取**标题、来源、链接、时间、来源国/语言**，不自动判定语调，不把新闻语气当作事实。失败时返回明确错误并写入采集记录。

社交媒体接入要求：

- 遵守平台条款与 API 限额；
- 不抓取私密内容、不绕过访问控制；
- 不建立隐蔽账号、不使用机器人放大；
- 对个人信息做最小化与脱敏；
- 保留原始链接与时间戳，供人工核验。

## 4. 法律文本

系统引用：

- UNCLOS 第 2、3、13、17、19、21、27、33、56、60、73、87、98、110、121 条等；
- 中国《海警法》第三章（海上执法措施）、第四章（武力使用）等章节级要点；
- 中国《领海及毗连区法》《专属经济区和大陆架法》《渔业法》《海上交通安全法》《海洋环境保护法》；
- IMO COLREG、SOLAS、SAR、SUA；
- UN Charter 第 2(4)、33 条；
- DOC 2002、CUES 2014、2016 仲裁案双方立场；
- UNCLOS 中英文本地 PDF（`/docs/unclos_e.pdf`、`/docs/unclos_c.pdf`）。

**限制**：

- 章节级引用不能替代逐条法律意见；
- 岛礁法律属性、划界与历史性权利存在根本争议；
- 低潮高地、人工设施、岩礁的海洋权利不同；
- 争议海域强制措施默认降级，必须由法制/外交/上级逐案审查；
- 本地 PDF 为阅读镜像，官方文本优先。

## 5. 威胁模型与公平性

`risk.py` 是透明加权启发式：

- 不使用受保护属性；
- 不预测“敌意”；
- 评分用于排序与提示，不用于授权武力；
- 输出置信度、方法、限制和证据数量；
- 目标身份未知时降低置信度、提高不确定性；
- 军舰/政府船有法定豁免与升级约束。

真实部署前需要：历史事件校准、专家标注、误报/漏报评估、对抗性测试与法律审查。

## 6. 认知域伦理

只支持：

- 真实、可核验、可归因的信息；
- 多语种事实卡、法律问答、第三方观察；
- 发现错误时公开更正；
- 以降低误判和升级风险为目标。

明确禁止：

- 虚假信息、深度伪造；
- 隐蔽账号、机器人放大；
- 定向骚扰、人肉搜索、隐私泄露；
- 针对记者/观察员的压制；
- 以救助为名改变主权现状。

## 7. 模型与 Agent 数据

- `lanhai/config/agents.json` 只保存 provider/model 绑定，不保存密钥；
- 密钥通过环境变量（`DEEPSEEK_API_KEY`、`DASHSCOPE_API_KEY`、`OPENAI_API_KEY`）注入；
- LLM 调用失败时回退规则引擎，日志标记 `RULE`；
- 任务输入、Agent 日志、红队问题、方案与模型绑定写入 SQLite 审计链；
- 不要把真实敏感数据发送给未批准的第三方模型。

## 8. 保留与安全

- 演示 SQLite 位于 `lanhai/var/lanhai.db`；
- 审计链为 SHA-256 前向哈希，能发现篡改，但不替代签名/时间戳服务；
- 生产环境应使用 TLS、身份认证、最小权限、数据库加密、备份与保留策略；
- 不要将真实敏感数据放入公开演示库。
