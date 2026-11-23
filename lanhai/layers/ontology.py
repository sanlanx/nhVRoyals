"""Dynamic ontology layer.

Palantir-style object/link/action/function model, kept intentionally small and
auditable: object types, link types, actions, read-only functions and declarative
behavior rules are registered at runtime, versioned and queryable over HTTP.
Data is fused by the data layer; this layer only maps/fuses it into objects.
"""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from ..config import CST, VAR, scenario_dt
from ..legal import COERCIVE, select
from ..plan import ACTION_LABELS, generate_plan

OBJECT_TYPES = {
    "feature": {"label": "岛礁/地名", "icon": "target", "description": "公开地理实体与法律属性"},
    "vessel": {"label": "演示舰船", "icon": "ship", "description": "合成编成与轨迹"},
    "reference_vessel": {"label": "公开参考舰", "icon": "ship", "description": "公开命名舰体资料，无轨迹"},
    "vessel_class": {"label": "舰级", "icon": "layers", "description": "公开舰级参考"},
    "incident": {"label": "事件", "icon": "alert", "description": "现场事件与威胁评估"},
    "country": {"label": "国家/地区", "icon": "globe", "description": "沿岸国、声索方与域外行动方"},
    "sea_area": {"label": "分析海区", "icon": "grid", "description": "分析图层，不是主权边界"},
    "legal_rule": {"label": "法律规则", "icon": "scale", "description": "海域—目标—措施规则"},
    "legal_instrument": {"label": "法律文本", "icon": "scale", "description": "UNCLOS、国内法、IMO 等"},
    "narrative": {"label": "叙事簇", "icon": "broadcast", "description": "公开叙事聚类"},
    "post": {"label": "公开报道", "icon": "link", "description": "新闻/示例帖文"},
    "source": {"label": "数据来源", "icon": "db", "description": "来源、许可与可靠性"},
}

LINK_TYPES = {
    "claimed_by": {"from": "feature", "to": "country", "label": "主张"},
    "controlled_by": {"from": "feature", "to": "country", "label": "公开控制"},
    "located_in": {"from": "feature", "to": "sea_area", "label": "位于"},
    "located_at": {"from": "incident", "to": "feature", "label": "发生地"},
    "involves": {"from": "incident", "to": "vessel", "label": "涉及"},
    "near": {"from": "vessel", "to": "feature", "label": "邻近"},
    "flags": {"from": "vessel", "to": "country", "label": "船旗"},
    "operated_by": {"from": "vessel", "to": "country", "label": "操作方"},
    "instance_of": {"from": "vessel", "to": "vessel_class", "label": "舰级"},
    "cites": {"from": "legal_rule", "to": "legal_instrument", "label": "引用"},
    "published_by": {"from": "post", "to": "source", "label": "来源"},
    "frames": {"from": "post", "to": "narrative", "label": "叙事框架"},
    "mentions": {"from": "post", "to": "feature", "label": "提及"},
    "resonates_in": {"from": "narrative", "to": "country", "label": "共鸣"},
}

RULES = [
    {"id": "BR-001", "name": "争议海域强制措施降级",
     "expr": {"all": [{"field": "zone.claim_based", "eq": True}, {"field": "action", "in": sorted(COERCIVE)}]},
     "effect": "conditional", "message": "争议/主张性海域的强制措施必须经法制、外交与上级审查。"},
    {"id": "BR-002", "name": "军用舰艇豁免",
     "expr": {"all": [{"field": "vessel.category", "eq": "navy"}, {"field": "action", "in": sorted(COERCIVE)}]},
     "effect": "block", "message": "军用舰艇享有主权豁免；不得登临、扣押或驱离。"},
    {"id": "BR-003", "name": "高升级风险预警",
     "expr": {"all": [{"field": "escalation_risk", "gte": 70}]},
     "effect": "warning", "message": "升级风险较高，应配置热线、第三方观察与降级触发点。"},
    {"id": "BR-004", "name": "AIS 关闭证据缺口",
     "expr": {"all": [{"field": "ais_on", "eq": False}]},
     "effect": "evidence_gap", "message": "目标 AIS 关闭，需雷达/光电交叉验证，不能仅凭 AIS 定性。"},
    {"id": "BR-005", "name": "高海况安全约束",
     "expr": {"all": [{"field": "weather.wave_height_m", "gte": 3}]},
     "effect": "safety", "message": "浪高≥3m，跳帮/小艇作业风险高，应降低物理强度。"},
    {"id": "BR-006", "name": "合成轨迹不得作为真实证据",
     "expr": {"all": [{"field": "track_synthetic", "eq": True}]},
     "effect": "info", "message": "演示轨迹为合成，不得作为真实 AIS 证据。"},
]


def _hash(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:20]


def _get(obj: Any, path: str, default=None):
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part, default)
        else:
            return default
        if cur is None:
            return default
    return cur


def _eval_expr(expr: dict, ctx: dict) -> bool:
    if "all" in expr:
        return all(_eval_expr(x, ctx) for x in expr["all"])
    if "any" in expr:
        return any(_eval_expr(x, ctx) for x in expr["any"])
    field = expr.get("field")
    value = _get(ctx, field)
    if "eq" in expr:
        return value == expr["eq"]
    if "neq" in expr:
        return value != expr["neq"]
    if "in" in expr:
        return value in expr["in"]
    if "gte" in expr:
        try:
            return float(value) >= float(expr["gte"])
        except Exception:
            return False
    if "lte" in expr:
        try:
            return float(value) <= float(expr["lte"])
        except Exception:
            return False
    return False


class OntologyLayer:
    layer = "ontology"

    def __init__(self, data):
        self.data = data
        self.dataset = data.snapshot()
        self._lock = threading.RLock()
        self.object_types = {k: {**v, "name": k, "properties": {}} for k, v in OBJECT_TYPES.items()}
        self.link_types = dict(LINK_TYPES)
        self.actions: dict[str, dict] = {}
        self.functions: dict[str, dict] = {}
        self.rules = [dict(x) for x in RULES]
        self.extensions_path = VAR / "ontology_extensions.json"
        self._register_defaults()
        self._load_extensions()
        self.refresh()

    # --------------------------------------------------------------- schema
    def _register_defaults(self):
        self.register_action("assess_incident", "评估事件威胁", "Recompute the transparent threat assessment for an incident.",
                            {"incident_id": "string"}, {"assessment": "object"}, self._action_assess, {"staff", "legal", "commander"})
        self.register_action("select_legal_options", "筛选法律措施", "Select legally conditioned options for an incident.",
                            {"incident_id": "string"}, {"legal": "object"}, self._action_legal, {"staff", "legal", "commander"})
        self.register_action("generate_plan", "生成联合方案", "Generate a physical/cognitive joint plan from ontology objects.",
                            {"incident_id": "string", "actions": "array?", "options": "object?"}, {"plan": "object"}, self._action_plan, {"staff", "legal", "commander"})
        self.register_action("refresh_data", "刷新公开数据", "Refresh Open-Meteo weather and public news with failure logging.",
                            {"news": "boolean?"}, {"status": "object"}, self._action_refresh, {"staff", "legal", "commander"})
        self.register_action("extend_object_type", "扩展本体类型", "Add a property to an object type at runtime (admin/ontology steward).",
                            {"type": "string", "property": "string", "dtype": "string?"}, {"schema": "object"}, self._action_extend, {"commander"})

        self.register_function("situation_summary", "态势摘要", "Counts, top threats and layer health.", self._fn_situation)
        self.register_function("feature_context", "岛礁上下文", "Feature, incidents, nearby vessels and posts.", self._fn_feature)
        self.register_function("vessel_context", "舰船上下文", "Vessel, class, track summary and incidents.", self._fn_vessel)
        self.register_function("threat_ranking", "威胁排序", "Incident assessments sorted by score.", self._fn_threats)
        self.register_function("legal_options", "法律选项", "Rules applicable to an incident.", self._fn_legal)
        self.register_function("warning_scan", "预警扫描", "Derived warnings from incidents, zones, AIS, weather and narratives.", self._fn_warnings)
        self.register_function("narrative_context", "叙事上下文", "Narratives and posts linked to a feature/incident.", self._fn_narrative)
        self.register_function("evidence_gaps", "证据缺口", "Evidence and source gaps for an incident.", self._fn_evidence)
        self.register_function("redteam_review", "红队审查", "Rule-based legal/escalation/evidence review.", self._fn_redteam)
        self.register_function("search", "本体搜索", "Search across ontology objects.", self._fn_search)
        self.register_function("report_brief", "任务简报汇总", "Assemble a concise human-readable task brief.", self._fn_report)

    def _load_extensions(self):
        try:
            ext = json.loads(self.extensions_path.read_text(encoding="utf-8"))
        except Exception:
            return
        for typename, props in (ext.get("object_types") or {}).items():
            if typename in self.object_types:
                self.object_types[typename]["properties"].update(props)

    def _save_extensions(self):
        data = {"object_types": {k: v.get("properties", {}) for k, v in self.object_types.items() if v.get("properties")}}
        self.extensions_path.parent.mkdir(parents=True, exist_ok=True)
        self.extensions_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def register_action(self, aid, label, description, inputs, outputs, handler, roles):
        self.actions[aid] = {"id": aid, "label": label, "description": description,
                             "inputs": inputs, "outputs": outputs, "roles": sorted(roles), "handler": handler}

    def register_function(self, fid, label, description, handler):
        self.functions[fid] = {"id": fid, "label": label, "description": description, "handler": handler}

    def register_rule(self, rule: dict):
        if not rule.get("id") or not rule.get("expr"):
            raise ValueError("rule requires id and expr")
        self.rules = [r for r in self.rules if r.get("id") != rule["id"]] + [rule]

    def schema(self) -> dict:
        objects = self.data.normalize()
        return {
            "version": _hash({"objects": list(self.object_types), "links": list(self.link_types), "rules": self.rules}),
            "layer": self.layer,
            "object_types": [{"name": k, **{x: y for x, y in v.items() if x != "handler"}} for k, v in self.object_types.items()],
            "link_types": [{"name": k, **v} for k, v in self.link_types.items()],
            "actions": [{"id": k, **{x: y for x, y in v.items() if x != "handler"}} for k, v in self.actions.items()],
            "functions": [{"id": k, "label": v["label"], "description": v["description"]} for k, v in self.functions.items()],
            "rules": self.rules,
            "counts": {**objects["counts"], "objects_by_type": objects["by_type"]},
            "method": "动态对象/关系/动作/函数注册；规则为声明式表达式；数据关系不等于主权或事实裁决。",
        }

    # ------------------------------------------------------------- materialize
    def refresh(self):
        with self._lock:
            normalized = self.data.normalize()
            self._objects = {o["id"]: o for o in normalized["objects"]}
            self._links = normalized["links"]
            self._by_type: dict[str, list[dict]] = {}
            for o in self._objects.values():
                self._by_type.setdefault(o["type"], []).append(o)
            self._adj: dict[str, list[dict]] = {}
            for l in self._links:
                self._adj.setdefault(l["from"], []).append(l)
                self._adj.setdefault(l["to"], []).append(l)

    def objects(self, object_type: str | None = None) -> list[dict]:
        if object_type:
            return sorted(self._by_type.get(object_type, []), key=lambda x: x["label"])
        return sorted(self._objects.values(), key=lambda x: (x["type"], x["label"]))

    def object(self, object_id: str) -> dict | None:
        o = self._objects.get(object_id)
        if not o:
            return None
        links = self._adj.get(object_id, [])
        neighbours = []
        for l in links:
            other = l["to"] if l["from"] == object_id else l["from"]
            if other in self._objects:
                neighbours.append({"link": l, "object": self._objects[other]})
        return {**o, "links": links, "neighbors": neighbours}

    def graph(self, object_type: str | None = None, limit: int = 500) -> dict:
        nodes = self.objects(object_type)[:limit]
        ids = {n["id"] for n in nodes}
        links = [l for l in self._links if l["from"] in ids and l["to"] in ids]
        return {"nodes": nodes, "links": links, "counts": {"nodes": len(nodes), "links": len(links)}}

    def search(self, query: str, limit: int = 30) -> list[dict]:
        q = (query or "").strip().lower()
        if not q:
            return []
        out = []
        for o in self._objects.values():
            blob = f"{o['label']} {o['id']} {json.dumps(o['properties'], ensure_ascii=False)}".lower()
            if q in blob:
                out.append({"id": o["id"], "type": o["type"], "label": o["label"],
                            "properties": {k: o["properties"].get(k) for k in ("name_en", "type", "status", "score", "tier") if k in o["properties"]}})
            if len(out) >= limit:
                break
        return out

    # --------------------------------------------------------------- actions
    def execute_action(self, action_id: str, params: dict, actor: str = "observer") -> dict:
        action = self.actions.get(action_id)
        if not action:
            raise KeyError(f"unknown action {action_id}")
        if actor not in action["roles"]:
            raise PermissionError(f"role {actor} cannot execute {action_id}")
        return action["handler"](params or {}, actor)

    def _action_assess(self, params, actor):
        iid = params.get("incident_id")
        if iid not in self.dataset.incident_map:
            raise KeyError("incident not found")
        return {"assessment": self.dataset.assessments[iid], "legal": self._legal_package(iid)}

    def _action_legal(self, params, actor):
        iid = params.get("incident_id")
        if iid not in self.dataset.incident_map:
            raise KeyError("incident not found")
        return {"legal": self._legal_package(iid)}

    def _action_plan(self, params, actor):
        iid = params.get("incident_id")
        if iid not in self.dataset.incident_map:
            raise KeyError("incident not found")
        assessment = self.dataset.assessments[iid]
        pkg = self._legal_package(iid)
        actions = params.get("actions")
        plan = generate_plan(self.dataset.incident_map[iid], assessment, pkg, actions,
                             params.get("options") or {}, actor)
        return {"plan": plan}

    def _action_refresh(self, params, actor):
        return {"status": self.data.refresh(include_news=bool(params.get("news", False)))}

    def _action_extend(self, params, actor):
        typename = str(params.get("type", ""))
        prop = str(params.get("property", ""))
        if typename not in self.object_types:
            raise ValueError("unknown object type")
        if not prop.replace("_", "").isalnum():
            raise ValueError("property must be alphanumeric/underscore")
        self.object_types[typename]["properties"][prop] = {"dtype": params.get("dtype") or "string", "added_at": datetime.now(CST).isoformat(timespec="seconds")}
        self._save_extensions()
        return {"schema": self.schema()}

    def _legal_package(self, incident_id: str):
        import copy
        pkg = copy.deepcopy(self.dataset.legal_packages[incident_id])
        return pkg

    # ------------------------------------------------------------- functions
    def call_function(self, function_id: str, params: dict | None = None) -> dict:
        fn = self.functions.get(function_id)
        if not fn:
            raise KeyError(f"unknown function {function_id}")
        return fn["handler"](params or {})

    def _fn_situation(self, params):
        stats = self.dataset.stats
        top = sorted(self.dataset.incidents, key=lambda i: i["assessment"]["score"], reverse=True)[:5]
        return {
            "stats": stats,
            "top_threats": [{"id": i["id"], "title": i["title"], "score": i["assessment"]["score"],
                             "tier": i["assessment"]["tier"], "zone": i["assessment"]["zone"]["short"],
                             "feature": (i.get("feature") or {}).get("name_zh")} for i in top],
            "freshness": {"weather": self.dataset.weather.get("mode"),
                          "live_posts": sum(1 for p in self.dataset.posts if not p.get("synthetic")),
                          "synthetic_posts": sum(1 for p in self.dataset.posts if p.get("synthetic"))},
            "ontology": self.data.normalize()["counts"],
        }

    def _fn_feature(self, params):
        fid = params.get("feature_id") or params.get("id")
        f = self.dataset.feature_map.get(fid)
        if not f:
            raise KeyError("feature not found")
        incidents = [self.dataset.enrich_incident(i) for i in self.dataset.incidents if i.get("feature_id") == fid]
        nearby = [self.dataset.vessel_map[v] for v in f.get("nearby_vessel_ids", []) if v in self.dataset.vessel_map]
        posts = [p for p in self.dataset.posts if fid in p.get("feature_ids", [])]
        return {"feature": f, "incidents": incidents, "nearby_vessels": nearby, "posts": posts}

    def _fn_vessel(self, params):
        vid = params.get("vessel_id") or params.get("id")
        v = self.dataset.vessel_map.get(vid)
        if not v:
            raise KeyError("vessel not found")
        incidents = [self.dataset.enrich_incident(i) for i in self.dataset.incidents if vid in i.get("vessel_ids", [])]
        return {"vessel": v, "track": self.dataset.tracks.get(vid), "incidents": incidents,
                "class": v.get("class_ref"), "synthetic": True}

    def _fn_threats(self, params):
        items = sorted(self.dataset.incidents, key=lambda i: i["assessment"]["score"], reverse=True)
        return {"items": [{"id": i["id"], "title": i["title"], "assessment": i["assessment"]} for i in items],
                "counts": {"total": len(items), "high": sum(1 for i in items if i["assessment"]["tier_key"] in ("high", "severe"))}}

    def _fn_legal(self, params):
        iid = params.get("incident_id")
        if iid not in self.dataset.incident_map:
            raise KeyError("incident not found")
        return {"incident_id": iid, "legal": self._legal_package(iid)}

    def _fn_warnings(self, params):
        warnings = []
        for inc in self.dataset.incidents:
            a = inc["assessment"]
            base = {"incident_id": inc["id"], "title": inc["title"], "feature": (inc.get("feature") or {}).get("name_zh"),
                    "zone": a["zone"]["short"], "score": a["score"], "tier": a["tier"], "time": inc.get("started_at")}
            if a["tier_key"] in ("high", "severe"):
                warnings.append({**base, "id": "W-" + inc["id"] + "-1", "severity": a["tier_key"],
                                 "type": "threat", "message": "高威胁事件，建议进入联合方案审查。",
                                 "recommendation": "启动法制审核、证据包与热线降级。"})
            if a["zone"]["claim_based"] and any(x["action"] in COERCIVE for x in (inc.get("legal") or {}).get("recommended", [])):
                warnings.append({**base, "id": "W-" + inc["id"] + "-2", "severity": "high",
                                 "type": "legal", "message": "争议海域出现强制措施选项。",
                                 "recommendation": "强制措施降为条件适用，优先监视/取证/外交沟通。"})
            if not a.get("ais_on"):
                warnings.append({**base, "id": "W-" + inc["id"] + "-3", "severity": "medium",
                                 "type": "evidence", "message": "目标 AIS 关闭，证据置信度下降。",
                                 "recommendation": "雷达/光电交叉验证并记录原始证据哈希。"})
            if a.get("weather", {}).get("wave_height_m", 0) >= 2.5:
                warnings.append({**base, "id": "W-" + inc["id"] + "-4", "severity": "medium",
                                 "type": "safety", "message": f"浪高 {a['weather']['wave_height_m']}m，小艇作业风险上升。",
                                 "recommendation": "降低物理强度，保持安全距离，优先救助准备。"})
            if a.get("narrative_pressure", 0) >= 70:
                warnings.append({**base, "id": "W-" + inc["id"] + "-5", "severity": "medium",
                                 "type": "narrative", "message": "叙事压力较高，存在信息真空/框架竞争。",
                                 "recommendation": "发布可核验双语事实卡，邀请第三方观察。"})
        order = {"severe": 0, "high": 1, "medium": 2, "low": 3}
        warnings.sort(key=lambda w: (order.get(w["severity"], 9), -w["score"]))
        return {"items": warnings, "counts": {"total": len(warnings),
                                               "severe": sum(1 for w in warnings if w["severity"] == "severe"),
                                               "high": sum(1 for w in warnings if w["severity"] == "high"),
                                               "medium": sum(1 for w in warnings if w["severity"] == "medium")},
                "generated_at": datetime.now(CST).isoformat(timespec="seconds")}

    def _fn_narrative(self, params):
        fid = params.get("feature_id")
        iid = params.get("incident_id")
        posts = self.dataset.posts
        if fid:
            posts = [p for p in posts if fid in p.get("feature_ids", [])]
        if iid and iid in self.dataset.incident_map:
            inc = self.dataset.incident_map[iid]
            posts = [p for p in posts if set(p.get("vessel_ids", [])) & set(inc.get("vessel_ids", [])) or inc.get("feature_id") in p.get("feature_ids", [])]
        nids = {n for p in posts for n in p.get("narrative_ids", [])}
        return {"posts": posts, "narratives": [n for n in self.dataset.narratives if n["id"] in nids],
                "counts": {"posts": len(posts), "narratives": len(nids)}}

    def _fn_evidence(self, params):
        iid = params.get("incident_id")
        inc = self.dataset.incident_map.get(iid)
        if not inc:
            raise KeyError("incident not found")
        a = inc["assessment"]
        live_posts = [p for p in a.get("linked_posts", []) if not p.get("synthetic")]
        gaps = []
        if not a.get("ais_on"):
            gaps.append("AIS 关闭：需要雷达/光电交叉验证")
        if len(live_posts) < 2:
            gaps.append("独立公开来源不足：目前主要依赖演示/单一来源")
        if not inc.get("source_ids"):
            gaps.append("缺少来源登记")
        if (inc.get("synthetic")):
            gaps.append("事件为合成演练，不能作为真实执法证据")
        return {"incident_id": iid, "gaps": gaps, "linked_posts": len(a.get("linked_posts", [])),
                "live_posts": len(live_posts), "source_ids": inc.get("source_ids", [])}

    def _fn_redteam(self, params):
        iid = params.get("incident_id")
        inc = self.dataset.incident_map.get(iid)
        if not inc:
            raise KeyError("incident not found")
        a = inc["assessment"]
        pkg = self.dataset.legal_packages[iid]
        issues = []
        if a["zone"]["claim_based"]:
            issues.append({"severity": "high", "area": "legal", "message": "争议海域：强制措施需法制/外交/上级审查。"})
        if a["primary_vessel"]["category"] == "navy":
            issues.append({"severity": "critical", "area": "legal", "message": "军用舰艇：只可监视伴航/CUES，不得登临扣押。"})
        if a["escalation_risk"] >= 70:
            issues.append({"severity": "high", "area": "escalation", "message": "升级风险高：必须配置热线与降级触发点。"})
        if not a.get("ais_on"):
            issues.append({"severity": "medium", "area": "evidence", "message": "AIS 关闭：证据置信度不足。"})
        return {"incident_id": iid, "issues": issues,
                "recommended_actions": [x["action"] for x in pkg.get("recommended", [])][:6],
                "boundary": "规则审查，不替代法律意见。"}

    def _fn_search(self, params):
        return {"query": params.get("q", ""), "items": self.search(params.get("q", ""))}

    def _fn_report(self, params):
        summary = params.get("summary") or "未提供上游方案摘要。"
        context = params.get("context") or {}
        return {
            "summary": summary,
            "context": context,
            "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
            "note": "简报由本体函数汇总；最终文本需人工审校。",
        }

    # --------------------------------------------------------------- rules
    def evaluate_rules(self, context: dict) -> list[dict]:
        out = []
        for r in self.rules:
            if _eval_expr(r["expr"], context):
                out.append({k: v for k, v in r.items() if k != "expr"})
        return out

    def status(self) -> dict:
        normalized = self.data.normalize()
        return {
            "layer": self.layer,
            "schema_version": self.schema()["version"],
            "objects": normalized["counts"]["objects"],
            "links": normalized["counts"]["links"],
            "object_types": len(self.object_types),
            "link_types": len(self.link_types),
            "actions": len(self.actions),
            "functions": len(self.functions),
            "rules": len(self.rules),
        }
