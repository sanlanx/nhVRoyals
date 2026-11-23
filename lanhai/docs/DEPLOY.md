# LANHAI 部署手册（v2.0.0）

本包是**离线优先**的演示系统：Python 标准库后端 + 原生前端，无 npm 构建、无外部 CDN、无第三方 Python 运行依赖。内部按 **数据层 → 动态本体层 → AGENT/SKILL/编排层 → 业务层** 组织，`/api/v2/*` 为分层接口，旧 `/api/*` 保留兼容。

> 它不是作战系统，不是执法指挥系统，不构成法律意见。演示轨迹为合成；公开参考舰不含轨迹/部署；真实 AIS 需另授权。

## 1. 环境要求

| 项目 | 要求 |
|---|---|
| Python | 3.11+（3.12 推荐） |
| 操作系统 | Windows 10/11、Linux、macOS |
| 端口 | 默认 `8776` |
| 浏览器 | 支持 WebGL 的 Edge / Chrome / Firefox |
| 内存 | 建议 ≥ 2 GB |
| 磁盘 | 解压后约 35 MB；运行时 SQLite/日志另计 |

不需要 `pip install`，不需要 Node/npm。

## 2. Windows 快速启动

解压后进入包根目录（包含 `lanhai/`、`START-HERE.md` 的目录）：

```powershell
python -m lanhai.server --port 8776
```

或双击：

```text
lanhai\run.bat
```

常驻运行：

```powershell
.\lanhai\deploy\start.ps1
.\lanhai\deploy\status.ps1
.\lanhai\deploy\stop.ps1
```

如果系统 `python` 不可用：

```powershell
$env:LANHAI_PYTHON = "C:\path\to\python.exe"
.\lanhai\deploy\start.ps1
```

打开：

- 控制台：<http://127.0.0.1:8776/>
- 健康检查：<http://127.0.0.1:8776/api/health>

## 3. Linux / macOS

```bash
python3 -m lanhai.server --host 0.0.0.0 --port 8776
```

生产环境建议前面加 Nginx/Caddy 反向代理、TLS 和身份认证；本演示默认只监听 `127.0.0.1`。

## 4. Docker

在包根目录：

```bash
docker build -f lanhai/Dockerfile -t lanhai-demo:2.0.0 .
docker run --rm -p 8776:8776 -v lanhai-var:/app/lanhai/var lanhai-demo:2.0.0
```

或：

```bash
docker compose -f lanhai/deploy/docker-compose.yml up -d --build
```

镜像以非 root 运行，健康检查访问 `/api/health`。SQLite/缓存保存在 `lanhai-var` volume。

## 5. 配置

### 5.1 端口/绑定

```bash
python -m lanhai.server --host 127.0.0.1 --port 8776
```

环境变量：`LANHAI_HOST`、`LANHAI_PORT`、`LANHAI_DB`、`LANHAI_VAR`。

### 5.2 模型绑定（可选）

编辑 `lanhai/config/agents.json`，为每个 Agent 指定 provider/model。支持任意 OpenAI-compatible 服务：

```powershell
$env:DEEPSEEK_API_KEY = "..."
$env:DASHSCOPE_API_KEY = "..."
$env:OPENAI_API_KEY = "..."
```

本地 Ollama：`http://127.0.0.1:11434/v1`。

没有 Key 或本地模型不可达时，8 个 Agent 自动回退 `RULE`，日志中不会伪标 `LLM`。详见 `lanhai/docs/AGENTS.md`。

### 5.3 实时数据

- 海况：`POST /api/data/refresh`，或数据治理页“刷新海况”；
- 新闻：`POST /api/data/refresh` / “抓取新闻”；
- 外部源失败会保留缓存并记录错误，不伪造成功；
- 真实 AIS：通过 `POST /api/ingest/track` 或 `/api/ingest/csv` 导入，需自行取得授权。

## 6. 数据与持久化

| 路径 | 内容 |
|---|---|
| `lanhai/data/` | 种子数据、OSM 补充、参考舰、法律文档登记 |
| `lanhai/static/geo/` | 预处理后的 Natural Earth 矢量 |
| `lanhai/static/docs/` | UNCLOS 中英文 PDF 镜像 |
| `lanhai/var/lanhai.db` | 方案、任务、采集记录、哈希链审计 |
| `lanhai/var/data_status.json` | 最近刷新/校验状态 |
| `lanhai/var/posts_live.json` | 最近抓取的公开新闻（如成功） |
| `lanhai/var/weather_live.json` | 最近海况缓存 |

备份：停止服务后复制 `lanhai/var/lanhai.db` 即可。删除 `lanhai/var/` 会重置方案/任务/审计，但不会删除种子数据。

## 7. 校验与测试

```bash
python -m unittest lanhai.tests.test_lanhai -v
```

包内附 `MANIFEST.json` 和 `SHA256SUMS.txt`，可用于解压后校验：

```powershell
# Windows
Get-FileHash .\lanhai\__init__.py -Algorithm SHA256
# 或按 SHA256SUMS.txt 逐项比对
```

数据校验 API：

```text
GET /api/data/validate
GET /api/data/status
GET /api/data/version
```

## 8. 目录结构

```text
START-HERE.md              部署入口
DEPLOY.md                  本文件
README.md                  完整说明
MANIFEST.json              版本、计数、文件清单
SHA256SUMS.txt             文件哈希
requirements.txt          说明：无第三方运行依赖
lanhai/
  server.py ...            后端（v1 兼容 + v2 分层 API）
  layers/                  data / ontology / agent / business / container
  config/agents.json       8 Agent 与模型绑定
  config/skills.json       15 个动态 SKILL
  config/orchestrations.json 4 个 DAG 编排
  static/                  前端与离线矢量
  data/                    种子数据
  docs/                    文档与截图
  tests/                   20 项测试
  deploy/                  Windows 启停、Compose
tools/                     数据重建脚本（可选）
```

## 9. 常见问题

**端口被占用**：`python -m lanhai.server --port 8780`。

**页面空白/3D 不显示**：确认浏览器启用 WebGL；2D 战术图仍可用。

**`python` 指向 Microsoft Store 别名**：安装 Python 3.11+，或设置 `LANHAI_PYTHON`。

**新闻抓取失败**：GDELT 可能限流、RSS 可能超时；数据治理页会显示 PARTIAL/ERROR，保留 DEMO 数据，不会冒充 LIVE。

**Docker 构建上下文**：必须在包根目录执行，`lanhai/deploy/docker-compose.yml` 的 context 是 `../..`。

## 10. 卸载

```powershell
.\lanhai\deploy\uninstall-autostart.ps1
.\lanhai\deploy\stop.ps1
```

删除解压目录即可。Docker：

```bash
docker compose -f lanhai/deploy/docker-compose.yml down -v
```
