# 澜海 LANHAI · 完整部署包

**版本：2.0.0**  
**产品：澜海 LANHAI**  
**构建时间：2026-11-09T14:43:59+08:00**

> 公开数据 / 合成场景 / 人工授权演示原型。不是作战系统，不是执法指挥系统，不构成法律意见。
> 演示舰船轨迹为合成；公开参考舰不含轨迹/部署；真实 AIS 需另行授权。

## 1. 30 秒启动

需要 Python 3.11+。在**本文件所在目录**执行：

```powershell
python -m lanhai.server --port 8776
```

或 Windows 双击：

```text
lanhai\run.bat
```

打开 <http://127.0.0.1:8776/>。

常驻：

```powershell
.\lanhai\deploy\start.ps1
.\lanhai\deploy\status.ps1
.\lanhai\deploy\stop.ps1
```

Docker：

```powershell
docker build -f lanhai/Dockerfile -t lanhai-demo:2.0.0 .
docker run --rm -p 8776:8776 -v lanhai-var:/app/lanhai/var lanhai-demo:2.0.0
```

## 2. 包内容

| 路径 | 说明 |
|---|---|
| `lanhai/` | 完整应用：后端、前端、离线矢量、种子数据、文档、测试 |
| `lanhai/deploy/` | Windows 启停、Compose |
| `lanhai/static/docs/` | UNCLOS 中英文 PDF 镜像 |
| `lanhai/tests/` | 20 项单元 + HTTP 集成测试 |
| `tools/` | 数据重建脚本（可选） |
| `MANIFEST.json` | 版本、计数、边界、文件清单 |
| `SHA256SUMS.txt` | 逐文件 SHA-256 |
| `verify_release.py` | 离线哈希校验 |
| `DEPLOY.md` | 详细部署手册 |

## 3. 数据规模

- 岛礁/地名：**137**（人工整理 **57** + OSM 公共地名 **80**）
- 演示舰船：**37**；公开命名参考舰：**15**
- 轨迹：**37** 条演示轨迹
- 事件：**10**；法律规则：**27**；法律文档：**2**
- 来源：**18**；叙事帖文：**16**（实时/演示状态在页面显示）

## 4. 校验

```powershell
python verify_release.py
python -m unittest lanhai.tests.test_lanhai -v
```

## 5. 边界

- 37 个演示目标与轨迹为合成，不是真实 AIS；
- 15 个公开参考舰无轨迹、无部署、无武器运用数据；
- OSM 只补充公共地名/坐标，不推断主权或占有；
- 法律摘要为章节级参考，具体条文以官方文本为准；
- 默认没有云端 API Key / 本地 Ollama，8 个 Agent 显示 `RULE`；配置后才标记 `LLM`；
- 认知域仅支持真实、可归因、可核验的公共沟通。

详细说明见 `README.md`、`DEPLOY.md`、`lanhai/docs/AGENTS.md`、`lanhai/docs/DATA-AND-LIMITS.md`。
