"""Business layer: situation, threat, warning, legal, cognitive and plan services."""
from __future__ import annotations

from datetime import datetime

from ..config import CST
from ..legal import select


class SituationService:
    def __init__(self, data, ontology):
        self.data = data
        self.ontology = ontology

    def overview(self) -> dict:
        summary = self.ontology.call_function("situation_summary", {})
        return {**summary, "layer": "business.situation"}

    def sea_areas(self) -> list[dict]:
        return self.data.snapshot().sea_areas

    def top_features(self, limit: int = 12) -> list[dict]:
        features = sorted(self.data.snapshot().features, key=lambda f: (
            0 if f.get("strategic_value") == "高" else 1, -(f.get("confidence") or 0)))
        return features[:limit]


class ThreatService:
    def __init__(self, data, ontology):
        self.data = data
        self.ontology = ontology

    def board(self) -> dict:
        ds = self.data.snapshot()
        items = sorted(ds.incidents, key=lambda i: i["assessment"]["score"], reverse=True)
        return {
            "items": [{"id": i["id"], "title": i["title"], "feature": (i.get("feature") or {}).get("name_zh"),
                       "zone": i["assessment"]["zone"], "score": i["assessment"]["score"],
                       "tier": i["assessment"]["tier"], "tier_key": i["assessment"]["tier_key"],
                       "confidence": i["assessment"]["confidence"],
                       "escalation_risk": i["assessment"]["escalation_risk"],
                       "narrative_pressure": i["assessment"]["narrative_pressure"],
                       "primary_vessel": (i.get("primary_vessel") or {}).get("name"),
                       "factors": i["assessment"]["factors"]} for i in items],
            "counts": {"total": len(items),
                       "severe": sum(1 for i in items if i["assessment"]["tier_key"] == "severe"),
                       "high": sum(1 for i in items if i["assessment"]["tier_key"] == "high"),
                       "elevated": sum(1 for i in items if i["assessment"]["tier_key"] == "elevated")},
            "layer": "business.threat",
        }

    def assess(self, incident_id: str) -> dict:
        return self.ontology.execute_action("assess_incident", {"incident_id": incident_id}, "observer")

    def get(self, incident_id: str) -> dict | None:
        ds = self.data.snapshot()
        inc = ds.incident_map.get(incident_id)
        return ds.enrich_incident(inc) if inc else None


class WarningService:
    def __init__(self, data, ontology):
        self.data = data
        self.ontology = ontology

    def active(self) -> dict:
        base = self.ontology.call_function("warning_scan", {})
        ds = self.data.snapshot()
        items = list(base["items"])
        status = self.data.status().get("data_status") or {}
        if status.get("partial") or status.get("errors"):
            items.insert(0, {
                "id": "W-DATA-PARTIAL", "severity": "medium", "type": "data",
                "title": "公开数据刷新部分失败",
                "message": "最近一次全量刷新存在外部源错误；系统保留了缓存。",
                "recommendation": "在数据治理页重试，并检查 GDELT/RSS 网络。",
                "time": status.get("finished_at"),
            })
        wx = ds.weather.get("generated_at")
        age = None
        if wx:
            try:
                from datetime import datetime as _dt
                age = round((datetime.now(CST) - _dt.fromisoformat(wx)).total_seconds() / 3600, 1)
            except Exception:
                age = None
        if age is not None and age > 12:
            items.insert(0, {
                "id": "W-WEATHER-STALE", "severity": "medium", "type": "data",
                "title": "海况缓存过期", "message": f"海况已 {age} 小时未更新。",
                "recommendation": "刷新 Open-Meteo 海况；官方预警优先。", "time": None,
            })
        if not any(not p.get("synthetic") for p in ds.posts):
            items.append({
                "id": "W-NEWS-DEMO", "severity": "info", "type": "data",
                "title": "新闻为演示数据", "message": "当前没有成功抓取的公开新闻，认知指标来自合成示例。",
                "recommendation": "在数据治理页抓取新闻，或保持“演示”标识。", "time": None,
            })
        order = {"severe": 0, "high": 1, "medium": 2, "info": 3, "low": 4}
        items.sort(key=lambda x: (order.get(x.get("severity"), 9), -(x.get("score") or 0)))
        return {"items": items, "counts": {
            "total": len(items),
            "severe": sum(1 for x in items if x.get("severity") == "severe"),
            "high": sum(1 for x in items if x.get("severity") == "high"),
            "medium": sum(1 for x in items if x.get("severity") == "medium"),
            "info": sum(1 for x in items if x.get("severity") == "info"),
        }, "layer": "business.warning"}


class LegalService:
    def __init__(self, data, ontology):
        self.data = data
        self.ontology = ontology

    def catalog(self) -> dict:
        ds = self.data.snapshot()
        return {
            "instruments": ds.legal_instruments,
            "documents": ds.legal_documents,
            "rules": ds.legal_rules,
            "prohibited": ds.prohibited,
            "zones": [
                {"key": "territorial", "label": "领海 0–12 nm"},
                {"key": "contiguous", "label": "毗连区 12–24 nm"},
                {"key": "eez", "label": "专属经济区 24–200 nm"},
                {"key": "high_seas", "label": "公海 >200 nm"},
            ],
            "layer": "business.legal",
            "note": "辅助参考，不构成法律意见；争议海域强制措施默认降级。",
        }

    def options(self, incident_id: str) -> dict:
        return self.ontology.execute_action("select_legal_options", {"incident_id": incident_id}, "observer")


class CognitiveService:
    def __init__(self, data, ontology):
        self.data = data
        self.ontology = ontology

    def overview(self) -> dict:
        ds = self.data.snapshot()
        live = [p for p in ds.posts if not p.get("synthetic")]
        return {
            "narratives": ds.narratives,
            "posts": ds.posts,
            "correlation": ds.correlation,
            "graph": ds.graph,
            "counts": {"narratives": len(ds.narratives), "posts": len(ds.posts),
                       "live": len(live), "synthetic": len(ds.posts) - len(live)},
            "layer": "business.cognitive",
            "boundary": "只支持真实、可归因、可核验的公共沟通。",
        }

    def context(self, feature_id: str | None = None, incident_id: str | None = None) -> dict:
        return self.ontology.call_function("narrative_context", {"feature_id": feature_id, "incident_id": incident_id})


class PlanService:
    def __init__(self, data, ontology, store=None):
        self.data = data
        self.ontology = ontology
        self.store = store

    def list(self) -> list[dict]:
        return self.store.list_plans() if self.store else []

    def get(self, plan_id: str) -> dict | None:
        return self.store.get_plan(plan_id) if self.store else None

    def generate(self, incident_id: str, actions: list[str] | None = None,
                 options: dict | None = None, actor: str = "staff") -> dict:
        if actor not in ("staff", "legal", "commander"):
            raise PermissionError("observer is read-only")
        out = self.ontology.execute_action("generate_plan", {
            "incident_id": incident_id, "actions": actions, "options": options or {},
        }, actor)
        plan = out["plan"]
        if self.store:
            plan = self.store.save_plan(plan, actor)
        return plan

    def approve(self, plan_id: str, actor: str, decision: str, note: str = "") -> dict | None:
        if actor != "commander":
            raise PermissionError("only commander can approve plans")
        return self.store.approve_plan(plan_id, actor, decision, note) if self.store else None


class BusinessLayer:
    layer = "business"

    def __init__(self, data, ontology, store=None):
        self.data = data
        self.ontology = ontology
        self.store = store
        self.situation = SituationService(data, ontology)
        self.threat = ThreatService(data, ontology)
        self.warning = WarningService(data, ontology)
        self.legal = LegalService(data, ontology)
        self.cognitive = CognitiveService(data, ontology)
        self.plans = PlanService(data, ontology, store)

    def overview(self) -> dict:
        return {
            "layer": self.layer,
            "situation": self.situation.overview(),
            "threat": self.threat.board()["counts"],
            "warning": self.warning.active()["counts"],
            "plans": len(self.plans.list()),
            "services": ["situation", "threat", "warning", "legal", "cognitive", "plan"],
            "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        }

    def status(self) -> dict:
        return {"layer": self.layer, "services": 6,
                "warnings": self.warning.active()["counts"],
                "plans": len(self.plans.list())}
