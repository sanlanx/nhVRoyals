# 多智能体与模型绑定

## 1. 设计原则

- **规则引擎决定行动，模型只做辅助**：目标解析、法律筛选、威胁评分、动作编排和红队检查由可审计的 Python 规则完成；LLM 只提供语言、假设、摘要与审校建议。
- **失败回退**：没有 API Key、网络不通或模型返回非法 JSON 时，自动回退本地规则引擎，并在任务日志中标明 `RULE`，不伪造 `LLM` 调用。
- **不同 Agent 可绑不同模型**：`lanhai/config/agents.json` 为每个 Agent 指定 provider/model；provider 支持任意 OpenAI-compatible 服务。
- **最小权限**：观察员只读；任务运行需要参谋/法制/指挥员角色；所有任务写入审计链。

## 2. Agent 编队

| Agent | 职责 | 默认绑定 | 可用工具 |
|---|---|---|---|
| `planner` | 自然语言 → 任务简报、目标、约束、澄清问题 | DeepSeek | 目标解析、任务模板 |
| `data` | 核对岛礁/舰船/事件/来源/置信度 | 本地规则 | 本体查询、轨迹 |
| `legal` | 海域、目标类别、军事豁免、争议降级 | 通义千问 | 27 条规则、15 部法律 |
| `risk` | 威胁、升级、叙事压力、海况解释 | DeepSeek | 透明加权模型 |
| `physical` | 物理域行动编组 | 本地规则 | 合法行动目录 |
| `cognitive` | 认知域公共沟通配对与伦理检查 | 通义千问 | 沟通护栏、事实卡 |
| `redteam` | 法律/升级/证据/伦理挑错 | OpenAI | 禁止事项、闸门 |
| `report` | 任务简报与方案摘要 | DeepSeek | Markdown/JSON |

## 2.1 v2 SKILL 与编排

v2.0 起，Agent 的能力由 **SKILL 能力库**（`lanhai/config/skills.json`）和 **DAG 编排**（`lanhai/config/orchestrations.json`）管理：

- SKILL 可动态注册、启停；只能通过 OntologyPort 调用本体函数/动作；
- 编排支持依赖、变量传递、就绪节点并行、运行留档；
- 页面：`/?view=arch`；API：`/api/v2/skills`、`/api/v2/orchestrations`、`/api/v2/runs`；
- 设计细节见 [ARCHITECTURE.md](ARCHITECTURE.md)。

## 3. 配置

编辑 `lanhai/config/agents.json`：

```json
{
  "providers": {
    "deepseek": {
      "type": "openai",
      "base_url": "https://api.deepseek.com/v1",
      "model": "deepseek-chat",
      "api_key_env": "DEEPSEEK_API_KEY"
    }
  },
  "agents": [
    {"id": "planner", "provider": "deepseek", "temperature": 0.2}
  ]
}
```

设置密钥（不要写进仓库）：

```powershell
$env:DEEPSEEK_API_KEY = "..."
$env:DASHSCOPE_API_KEY = "..."
$env:OPENAI_API_KEY = "..."
```

也可以覆盖环境变量：

```powershell
$env:LANHAI_PROVIDER_DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
$env:LANHAI_PROVIDER_DEEPSEEK_MODEL = "deepseek-chat"
$env:LANHAI_PROVIDER_OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"
$env:LANHAI_AGENT_PLANNER_PROVIDER = "ollama"
$env:LANHAI_AGENT_PLANNER_MODEL = "qwen2.5:7b"
```

### 本地 Ollama

```bash
ollama serve
ollama pull qwen2.5:7b
```

把对应 Agent 的 `provider` 改为 `"ollama"`。启动时系统会探测 `/v1/models`，不可达则自动回退规则引擎。

### 其他 OpenAI-compatible 服务

任何兼容 `/chat/completions` 的服务都可以作为 provider；`type` 填 `"openai"`，`base_url` 指向其 `/v1` 地址。

## 4. 查看状态

- 页面：`智能任务` → 智能体编队
- API：`GET /api/agents`
- 任务：`POST /api/tasks`；解析：`POST /api/tasks/parse`

`/api/agents` 返回示例：

```json
{
  "llm_available": false,
  "agents": [
    {"id": "planner", "provider": "rule", "preferred_provider": "deepseek",
     "model": "lanhai-rule-v1", "mode": "rule", "reason": "未配置 DEEPSEEK_API_KEY"}
  ]
}
```

## 5. 输入示例

> 针对仁爱礁补给编队，生成未来 24 小时联合执法方案。避免登临，优先取证和降级，中英双语，并邀请第三方观察。

系统解析为：

- 事件：`INC-001`；
- 目标：`deescalate`、`evidence`、`legal_narrative`；
- 约束：`avoid_boarding`、`minimize_escalation`、`preserve_evidence`、`third_party`、`bilingual`；
- 时间窗：24 小时；
- 输出：任务简报、联合方案、法律提示、公共沟通提示、红队问题。

## 6. 安全边界

- LLM 输出不作为行动命令；
- 不允许模型编造坐标、舰艇、法律条文或死亡数字；
- 不允许生成虚假信息、隐蔽账号、机器人放大、定向骚扰；
- 所有强制措施仍需法制审核与人类授权；
- 模型调用失败、超时或返回非法 JSON 时，规则引擎接管；
- 任务文本、模型绑定、Agent 日志与方案写入 SQLite 审计链。

## 7. 已知限制

- 当前交付环境没有配置云端 API Key，也没有本地 Ollama，因此默认 8 个 Agent 均显示 `RULE`。
- 规则解析是关键词 + 实体匹配，不是通用语义理解；复杂需求建议由参谋在任务简报中补充。
- 不同模型能力差异需要在真实环境中测试；建议先用低风险演练任务验证 JSON 稳定性与法律措辞。
- LLM 辅助文本需要人工审校，尤其是法律结论、数字与行动动词。
