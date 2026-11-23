"""Multi-agent task compiler with provider bindings and deterministic fallback.

Design rule: LLMs may advise on language and framing, but the operational
selection, legal gate and effect calculation stay in the auditable rule engine.
This prevents a model hallucination from becoming an action recommendation.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import CST
from .legal import COERCIVE
from .plan import ACTION_LABELS, generate_plan

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config" / "agents.json"

OBJECTIVES = {
    "deescalate": ["降级", "避免升级", "稳定", "克制", "脱离接触"],
    "evidence": ["取证", "证据", "记录", "留证", "可核验"],
    "fisheries": ["护渔", "渔船", "渔民", "渔业", "非法捕捞"],
    "smuggling": ["走私", "海关", "偷渡"],
    "navigation": ["航行安全", "商船", "航道", "避碰"],
    "legal_narrative": ["法律", "舆论", "叙事", "澄清", "国际法", "信息发布"],
    "sar": ["搜救", "救助", "救援", "遇险"],
    "pollution": ["污染", "环境", "油污", "生态"],
    "deterrence": ["威慑", "驱离", "强制", "果断"],
}
CONSTRAINTS = {
    "avoid_boarding": ["避免登临", "不登临", "不要登临", "禁止登临", "不跳帮"],
    "avoid_force": ["避免武力", "不使用武力", "不动武", "非武力", "不要开火"],
    "minimize_escalation": ["降级", "避免升级", "稳定", "克制", "不要刺激"],
    "preserve_evidence": ["取证", "证据", "记录", "留证", "哈希"],
    "third_party": ["第三方", "观察员", "独立观察", "邀请媒体"],
    "bilingual": ["双语", "英文", "中英", "英语"],
    "no_publicity": ["不公开", "不要发布", "低调", "避免公开", "暂不发布"],
    "daylight": ["白天", "避免夜间", "不夜间"],
    "short_window": ["30分钟", "一小时内", "快速", "尽快"],
}
COERCIVE_ACTIONS = {"intercept_stop", "board_inspect", "expel", "seize_detain"}


def _now():
    return datetime.now(CST).isoformat(timespec="seconds")


class LLMClient:
    def __init__(self, provider: dict):
        self.provider = provider
        self.base_url = (provider.get("base_url") or "").rstrip("/")
        self.model = provider.get("model") or "unknown"
        key_env = provider.get("api_key_env") or ""
        self.api_key = provider.get("_inline_key") or (os.environ.get(key_env, "") if key_env else "")
        self.timeout = int(provider.get("timeout_s") or 35)

    def available(self) -> tuple[bool, str]:
        ptype = self.provider.get("type", "rule")
        if ptype == "rule":
            return False, "本地规则引擎"
        if not self.base_url:
            return False, "未配置 base_url"
        local = "127.0.0.1" in self.base_url or "localhost" in self.base_url
        if not local and not self.api_key:
            env = self.provider.get("api_key_env") or "API key"
            return False, f"未配置 {env}"
        return True, "ready"

    def chat(self, messages: list[dict], temperature: float = 0.2, max_tokens: int = 900) -> str:
        url = self.base_url + "/chat/completions"
        body = {
            "model": self.model, "messages": messages,
            "temperature": temperature, "max_tokens": max_tokens,
        }
        headers = {"Content-Type": "application/json", "User-Agent": "LANHAI-Agent/1.0"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            raw = urllib.request.urlopen(req, timeout=self.timeout).read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            # Some compatible providers reject response_format / max_tokens; retry once lighter.
            if exc.code in (400, 422):
                body.pop("max_tokens", None)
                req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
                raw = urllib.request.urlopen(req, timeout=self.timeout).read().decode("utf-8")
            else:
                raise
        data = json.loads(raw)
        return data["choices"][0]["message"]["content"]


class AgentRegistry:
    def __init__(self, path: Path = CONFIG):
        self.path = path
        self.config = json.loads(path.read_text(encoding="utf-8"))
        self.providers = self.config.get("providers", {})
        self.agents = self.config.get("agents", [])
        self._resolve_env()
        self.status = self._status()

    def _resolve_env(self):
        for pid, p in self.providers.items():
            prefix = "LANHAI_PROVIDER_" + re.sub(r"[^A-Za-z0-9]", "_", pid).upper() + "_"
            for key, env_key in (("base_url", "BASE_URL"), ("model", "MODEL"), ("api_key_env", "API_KEY_ENV")):
                if os.environ.get(prefix + env_key):
                    p[key] = os.environ[prefix + env_key]
            if os.environ.get(prefix + "API_KEY"):
                p["_inline_key"] = os.environ[prefix + "API_KEY"]
        for a in self.agents:
            prefix = "LANHAI_AGENT_" + a["id"].upper() + "_"
            if os.environ.get(prefix + "PROVIDER"):
                a["provider"] = os.environ[prefix + "PROVIDER"]
            if os.environ.get(prefix + "MODEL"):
                a["model"] = os.environ[prefix + "MODEL"]

    def _status(self) -> dict:
        providers = {}
        for pid, p in self.providers.items():
            p = dict(p)
            if p.get("_inline_key"):
                p["api_key_env"] = ""
                p["_has_inline_key"] = True
            client = LLMClient(p)
            ok, reason = client.available()
            if ok and ("127.0.0.1" in (p.get("base_url") or "") or "localhost" in (p.get("base_url") or "")):
                try:
                    probe = urllib.request.Request((p.get("base_url") or "").rstrip("/") + "/models",
                                                   headers={"User-Agent": "LANHAI-Agent/1.0"})
                    urllib.request.urlopen(probe, timeout=2.2).read(64)
                except Exception:
                    ok, reason = False, "本地 OpenAI-compatible 服务未响应"
            providers[pid] = {
                "id": pid, "label": p.get("label", pid), "type": p.get("type", "rule"),
                "model": p.get("model", ""), "base_url": p.get("base_url", ""),
                "available": ok, "reason": reason,
                "description": p.get("description", ""),
            }
        agents = []
        for a in self.agents:
            pid = a.get("provider", "rule")
            p = self.providers.get(pid, self.providers.get("rule", {}))
            ok = providers.get(pid, {}).get("available", False)
            reason = providers.get(pid, {}).get("reason", "fallback")
            agents.append({
                "id": a["id"], "name": a.get("name", a["id"]), "role": a.get("role", ""),
                "provider": pid if ok else "rule",
                "preferred_provider": pid,
                "model": (p.get("model") if ok else "lanhai-rule-v1"),
                "mode": "llm" if ok else "rule",
                "status": "ready" if ok else "fallback",
                "reason": reason if not ok else "已连接",
            })
        return {"providers": providers, "agents": agents,
                "llm_available": any(p["available"] for p in providers.values() if p["type"] != "rule"),
                "generated_at": _now()}

    def agent(self, agent_id: str) -> dict:
        return next((a for a in self.status["agents"] if a["id"] == agent_id), self.status["agents"][0])

    def client_for(self, agent_id: str) -> tuple[LLMClient | None, dict]:
        a = next((x for x in self.agents if x["id"] == agent_id), None)
        if not a:
            return None, self.agent(agent_id)
        pid = a.get("provider", "rule")
        status = self.status["providers"].get(pid, {})
        if not status.get("available") or pid == "rule":
            return None, self.agent(agent_id)
        p = dict(self.providers.get(pid, {}))
        client = LLMClient(p)
        return client, {**self.agent(agent_id), "model": p.get("model"), "provider": pid, "mode": "llm"}


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    raw = m.group(1) if m else text
    try:
        return json.loads(raw)
    except Exception:
        start, end = raw.find("{"), raw.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(raw[start:end + 1])
            except Exception:
                return None
    return None


class TaskCompiler:
    def __init__(self, data, store=None):
        self.data = data
        self.store = store
        self.registry = AgentRegistry()

    # ------------------------------------------------------------------ parse
    def parse(self, text: str) -> dict:
        text = (text or "").strip()
        low = text.lower()
        target, target_type, assumptions = self._find_target(text)
        objective_keys = [k for k, words in OBJECTIVES.items() if any(w in text for w in words)]
        constraints = [k for k, words in CONSTRAINTS.items() if any(w in text for w in words)]
        if not objective_keys:
            objective_keys = ["deescalate", "evidence"] if any(w in text for w in ("稳定", "降级", "避免")) else ["evidence", "legal_narrative"]
        risk = "低" if "avoid_force" in constraints or "minimize_escalation" in constraints else "高" if any(w in text for w in ("强制", "果断", "立即驱离")) else "中"
        time_window = self._time_window(text)
        language = "bilingual" if "bilingual" in constraints or any(w in text for w in ("中英", "双语", "英文")) else "zh"
        intent = "assess" if any(w in text for w in ("评估", "威胁", "风险", "研判")) else "report" if any(w in text for w in ("复盘", "报告", "总结")) else "plan"
        questions = []
        if not target:
            questions.append("未识别到明确对象。当前按最高威胁事件预演；可指定事件编号、岛礁名或舰船名。")
        if risk == "高" and target and (target.get("assessment", {}).get("zone", {}).get("claim_based") or target_type == "incident"):
            questions.append("目标位于争议/主张性海域。是否将“监视、取证、热线”设为优先，强制措施需法制与上级批准？")
        if "no_publicity" in constraints and "third_party" in constraints:
            questions.append("“不公开”与“邀请第三方观察”存在张力，请确认是否允许有限、可归因的第三方观察。")
        brief = {
            "intent": intent,
            "objective_keys": objective_keys,
            "objective_text": "、".join({
                "deescalate": "降低升级风险", "evidence": "固定可核验证据", "fisheries": "保护渔业与渔民安全",
                "smuggling": "查处走私", "navigation": "维护航行安全", "legal_narrative": "澄清法律立场与事实",
                "sar": "组织海上救助", "pollution": "控制污染与取证", "deterrence": "形成有效执法存在",
            }.get(k, k) for k in objective_keys),
            "constraints": constraints,
            "risk_tolerance": risk,
            "time_window_hours": time_window,
            "language": language,
            "target_type": target_type,
            "target_id": target.get("id") if target else None,
            "target_label": target.get("title") or target.get("name_zh") or target.get("name") if target else None,
            "incident_id": target.get("id") if target_type == "incident" else None,
            "assumptions": assumptions,
            "questions": questions,
            "required_outputs": ["task_brief", "joint_plan", "legal_note", "comms_note", "redteam_notes"],
            "confidence": 0.88 if target else 0.55,
        }
        return brief

    def _time_window(self, text: str) -> int:
        m = re.search(r"(\d{1,3})\s*(小时|h|H)", text)
        if m:
            return max(1, min(168, int(m.group(1))))
        if "一周" in text or "7天" in text:
            return 168
        if "48" in text:
            return 48
        if "72" in text:
            return 72
        if any(w in text for w in ("30分钟", "一小时内", "快速")):
            return 6
        return 24

    def _find_target(self, text: str):
        # exact incident id
        m = re.search(r"INC-\d{3}", text, re.I)
        if m and m.group(0).upper() in self.data.incident_map:
            return self.data.incident_map[m.group(0).upper()], "incident", []
        candidates = []
        for inc in self.data.incidents:
            if inc["title"] in text or (inc.get("feature") and inc["feature"].get("name_zh") in text):
                candidates.append((len(inc["title"]), inc, "incident"))
        for f in self.data.features:
            if len(f.get("name_zh", "")) >= 2 and f["name_zh"] in text:
                candidates.append((len(f["name_zh"]), f, "feature"))
            elif f.get("name_en") and len(f["name_en"]) >= 4 and f["name_en"].lower() in text.lower():
                candidates.append((len(f["name_en"]), f, "feature"))
        for v in self.data.vessels:
            if len(v.get("name", "")) >= 3 and v["name"] in text:
                candidates.append((len(v["name"]), v, "vessel"))
        if candidates:
            candidates.sort(key=lambda x: (x[0], 0 if x[2] == "incident" else 1), reverse=True)
            _, obj, typ = candidates[0]
            if typ == "feature":
                incs = [i for i in self.data.incidents if i.get("feature_id") == obj["id"]]
                incs.sort(key=lambda i: i["assessment"]["score"], reverse=True)
                if incs:
                    return incs[0], "feature", [f"按岛礁“{obj['name_zh']}”匹配到最高威胁事件 {incs[0]['id']}。"]
                return None, "feature", [f"岛礁“{obj['name_zh']}”暂无关联事件，需先生成监视任务。"]
            if typ == "vessel":
                incs = [i for i in self.data.incidents if obj["id"] in i.get("vessel_ids", [])]
                incs.sort(key=lambda i: i["assessment"]["score"], reverse=True)
                if incs:
                    return incs[0], "vessel", [f"按舰船“{obj['name']}”匹配到事件 {incs[0]['id']}。"]
                return None, "vessel", [f"舰船“{obj['name']}”暂无关联事件。"]
            return obj, "incident", []
        top = sorted(self.data.incidents, key=lambda i: i["assessment"]["score"], reverse=True)[0]
        return top, "incident", [f"未识别到指定对象，默认选择当前最高威胁事件 {top['id']}（{top['title']}）。"]

    # -------------------------------------------------------------------- run
    def run(self, text: str, options: dict | None = None, actor: str = "commander") -> dict:
        options = options or {}
        brief = self.parse(text)
        # Structured UI options override / extend the text parser.
        if isinstance(options.get("constraints"), list):
            brief["constraints"] = list(dict.fromkeys(brief.get("constraints", []) + [str(x) for x in options["constraints"]]))
        if options.get("risk_tolerance") in ("低", "中", "高"):
            brief["risk_tolerance"] = options["risk_tolerance"]
        if options.get("time_window_hours"):
            brief["time_window_hours"] = max(1, min(168, int(options["time_window_hours"])))
        if options.get("language") in ("zh", "en", "bilingual"):
            brief["language"] = options["language"]
        if brief["language"] == "bilingual" and "bilingual" not in brief["constraints"]:
            brief["constraints"].append("bilingual")
        # Optional planner advisory: only enriches language, never changes the
        # rule-based action selection.
        planner_advisory = self._advisory(
            "planner",
            "你是海上执法任务规划助手。只输出建议，不产生命令。用户需求：\n" + text +
            "\n请用中文给出3-5条任务假设、需要澄清的问题和输出清单。不要编造坐标、舰艇或法律条文。",
        )
        if planner_advisory:
            brief["planner_advisory"] = planner_advisory
        incident_id = brief.get("incident_id")
        if not incident_id:
            incident_id = sorted(self.data.incidents, key=lambda i: i["assessment"]["score"], reverse=True)[0]["id"]
            brief["assumptions"].append(f"未指定可执行事件，按最高威胁事件 {incident_id} 预演。")
        inc = self.data.incident_map[incident_id]
        assessment = self.data.assessments[incident_id]
        legal_pkg = self.data.legal_packages[incident_id]
        constraints = set(brief["constraints"])
        physical, cognitive = self._choose_actions(legal_pkg, constraints, brief["objective_keys"])
        plan_options = {
            "objective": options.get("objective") or brief["objective_text"] + "；在可核查证据与法律审查基础上完成任务。",
            "constraints": [self._constraint_label(c) for c in constraints],
            "time_window_hours": brief["time_window_hours"],
            "language": brief["language"],
            "risk_tolerance": brief["risk_tolerance"],
            "user_brief": text,
            "planner_advisory": planner_advisory,
        }
        logs = []
        t0 = time.time()
        logs.append(self._agent_log("planner", "rule" if not planner_advisory else "llm",
                                    f"识别 {brief['target_type']} / {brief['target_label']}；目标 {brief['objective_text']}",
                                    t0, advisory=planner_advisory))
        t0 = time.time()
        logs.append(self._agent_log("data", "rule",
                                    f"核验 {len(self.data.features)} 个岛礁、{len(self.data.vessels)} 个演示目标；"
                                    f"事件 {incident_id} 关联 {len(inc.get('vessel_ids', []))} 艘船、"
                                    f"{len(assessment.get('linked_posts', []))} 条报道。", t0))
        t0 = time.time()
        logs.append(self._agent_log("legal", "rule",
                                    f"海域：{assessment['zone']['label']}；推荐 {len(legal_pkg.get('recommended', []))} 项、"
                                    f"条件适用 {len(legal_pkg.get('conditional', []))} 项；军舰豁免与争议海域降级已检查。", t0))
        t0 = time.time()
        logs.append(self._agent_log("risk", "rule",
                                    f"威胁 {assessment['score']}（{assessment['tier']}），升级风险 {assessment['escalation_risk']}，"
                                    f"叙事压力 {assessment['narrative_pressure']}，置信度 {assessment['confidence']}%。", t0))
        t0 = time.time()
        logs.append(self._agent_log("physical", "rule",
                                    f"物理域编组：{'、'.join(ACTION_LABELS.get(a, a) for a in physical)}。", t0))
        t0 = time.time()
        cog_advice = self._advisory(
            "cognitive",
            "你是公共沟通审校员。只使用可核验事实，禁止虚假信息、隐蔽账号、机器人放大。"
            "请对以下行动给出2条可归因的公共沟通要点：\n" + "、".join(ACTION_LABELS.get(a, a) for a in physical),
        )
        logs.append(self._agent_log("cognitive", "rule" if not cog_advice else "llm",
                                    f"认知域编组：{'、'.join(ACTION_LABELS.get(a, a) for a in cognitive)}。", t0, advisory=cog_advice))
        t0 = time.time()
        legal_advice = self._advisory(
            "legal",
            "你是海上执法法律审校助手。请指出下列方案的法律风险、需要人工审查的闸门和禁止事项，"
            "不要编造条文。方案海域：" + assessment["zone"]["label"] + "；动作：" +
            "、".join(ACTION_LABELS.get(a, a) for a in physical + cognitive),
        )
        if legal_advice:
            for entry in logs:
                if entry.get("agent") == "legal":
                    entry["advisory"] = legal_advice[:1200]
        plan = generate_plan(inc, assessment, legal_pkg, physical + cognitive, plan_options, actor)
        plan["user_brief"] = text
        plan["task_brief"] = brief
        plan["agent_trace"] = logs
        plan["constraints"] = list(dict.fromkeys(plan["constraints"] + plan_options["constraints"]))
        redteam = self._redteam(plan, assessment,
                                plan.get("selected_actions", {}).get("physical", physical),
                                plan.get("selected_actions", {}).get("cognitive", cognitive),
                                constraints)
        t0 = time.time()
        logs.append(self._agent_log("redteam", "rule",
                                    f"发现 {len(redteam)} 项需要人工关注的事项。", t0,
                                    advisory=self._advisory("redteam",
                                                            "你是红队审校员。只指出法律、升级、证据、伦理和误判风险，"
                                                            "不提供战术细节。请审查：" + plan["summary"])))
        t0 = time.time()
        report_advice = self._advisory(
            "report",
            "请把以下联合方案压缩成一段面向指挥员的中文摘要（不超过180字），不得改变行动、数字或法律结论：\n" + plan["summary"],
        )
        logs.append(self._agent_log("report", "rule" if not report_advice else "llm",
                                    "已生成任务简报、联合方案、法律提示与公共沟通提示。", t0, advisory=report_advice))
        task_id = "TASK-" + datetime.now(CST).strftime("%Y%m%d-%H%M") + "-" + uuid.uuid4().hex[:4].upper()
        plan["task_id"] = task_id
        task = {
            "id": task_id, "status": "completed", "user_input": text,
            "brief": brief, "questions": brief.get("questions", []),
            "incident_id": incident_id, "plan_id": plan["id"], "plan": plan,
            "agents": logs, "redteam": redteam,
            "model_status": self.registry.status,
            "created_at": _now(), "created_by": actor,
            "summary": report_advice or plan["summary"],
            "disclaimer": plan["disclaimer"],
        }
        if self.store:
            self.store.save_plan(plan, actor)
            self.store.save_task(task, actor)
        return task

    def _advisory(self, agent_id: str, prompt: str) -> str | None:
        client, meta = self.registry.client_for(agent_id)
        if not client:
            return None
        try:
            return client.chat([
                {"role": "system", "content": "你是 LANHAI 的辅助审校智能体。只提供可核验、可归因、非命令性的建议；不得编造事实、坐标、舰艇或法律条文。"},
                {"role": "user", "content": prompt},
            ], temperature=0.2, max_tokens=500)
        except Exception as exc:  # noqa: BLE001
            return f"[LLM 调用失败，已回退规则引擎] {str(exc)[:160]}"

    def _choose_actions(self, legal_pkg: dict, constraints: set[str], objectives: list[str]) -> tuple[list[str], list[str]]:
        rec = legal_pkg.get("recommended", [])
        physical = [x["action"] for x in rec if x.get("domain") == "physical"]
        cognitive = [x["action"] for x in rec if x.get("domain") == "cognitive"]
        if "avoid_boarding" in constraints:
            physical = [a for a in physical if a not in ("board_inspect", "seize_detain")]
            cognitive = [a for a in cognitive if a != "after_action_transparency"]
        if "avoid_force" in constraints or "minimize_escalation" in constraints:
            physical = [a for a in physical if a not in ("expel", "intercept_stop", "seize_detain", "board_inspect")]
        if "no_publicity" in constraints:
            cognitive = [a for a in cognitive if a not in ("public_evidence_package", "fact_check_response", "third_party_observer")]
            cognitive.append("hotline_deescalation")
        if "third_party" in constraints and "no_publicity" not in constraints:
            cognitive.append("third_party_observer")
        if "preserve_evidence" in constraints or "evidence" in objectives:
            cognitive.append("public_evidence_package")
        if "no_publicity" in constraints:
            cognitive = [a for a in cognitive if a not in ("public_evidence_package", "fact_check_response", "third_party_observer")]
        if "legal_narrative" in objectives:
            cognitive.append("legal_position_brief")
        if "deescalate" in objectives:
            cognitive.append("hotline_deescalation")
        if not physical:
            physical = ["observe_record"]
        physical = list(dict.fromkeys(physical))[:3]
        cognitive = list(dict.fromkeys(cognitive))[:5]
        return physical, cognitive

    def _constraint_label(self, key: str) -> str:
        return {
            "avoid_boarding": "避免登临/扣押，优先非接触手段",
            "avoid_force": "避免使用武力，保持安全距离",
            "minimize_escalation": "以降级与稳定为首要目标",
            "preserve_evidence": "证据先行，原始文件与哈希链留存",
            "third_party": "邀请可归因的第三方观察",
            "bilingual": "关键信息中英双语",
            "no_publicity": "暂不公开敏感影像，仅通过热线/外交沟通",
            "daylight": "尽量在白天实施，避免夜间高风险动作",
            "short_window": "压缩决策与信息发布窗口",
        }.get(key, key)

    def _redteam(self, plan: dict, assessment: dict, physical: list[str], cognitive: list[str], constraints: set[str]) -> list[dict]:
        issues = []
        coercive = [a for a in physical if a in COERCIVE_ACTIONS]
        if assessment["zone"]["claim_based"] and coercive:
            issues.append({"level": "high", "area": "legal",
                           "issue": "争议/主张性海域包含强制措施，必须通过法制、外交与上级闸门。",
                           "suggestion": "默认改为监视、取证、喊话与热线；强制措施单独列示并等待批准。"})
        if assessment["primary_vessel"]["category"] == "navy" and coercive:
            issues.append({"level": "critical", "area": "legal", "issue": "对军用舰艇使用海警强制措施违反豁免原则。",
                           "suggestion": "删除强制措施，改为监视伴航、CUES与外交沟通。"})
        if not assessment.get("ais_on"):
            issues.append({"level": "medium", "area": "evidence", "issue": "目标 AIS 关闭，轨迹置信度下降。",
                           "suggestion": "以雷达/光电交叉验证，避免仅凭 AIS 定性。"})
        if assessment["escalation_risk"] >= 70 and "hotline_deescalation" not in cognitive:
            issues.append({"level": "high", "area": "escalation", "issue": "升级风险较高但未配置热线降级。",
                           "suggestion": "加入热线/外交降级与安全距离复核。"})
        if "public_evidence_package" not in cognitive:
            issues.append({"level": "medium", "area": "cognitive", "issue": "未配置可核验证据包，叙事易被单一来源塑造。",
                           "suggestion": "在不泄露敏感信息的前提下加入双语事实卡。"})
        if "no_publicity" in constraints:
            issues.append({"level": "medium", "area": "cognitive", "issue": "用户要求暂不公开；需确保热线/外交渠道同步，避免信息真空。",
                           "suggestion": "先走定向外交/热线，保留后续公开证据包。"})
        if assessment.get("weather", {}).get("wave_height_m", 0) >= 3:
            issues.append({"level": "medium", "area": "safety", "issue": "浪高≥3m，跳帮/小艇作业风险高。",
                           "suggestion": "降低物理强度，优先远距离监视与救助。"})
        return issues

    def _agent_log(self, agent_id: str, mode: str, summary: str, t0: float, advisory: str | None = None) -> dict:
        a = self.registry.agent(agent_id)
        out = {
            "agent": agent_id, "name": a["name"], "provider": a["provider"], "model": a["model"],
            "preferred_provider": a["preferred_provider"], "mode": mode, "status": "ok",
            "duration_ms": int((time.time() - t0) * 1000), "summary": summary,
        }
        if advisory:
            out["advisory"] = advisory[:1200]
        return out
