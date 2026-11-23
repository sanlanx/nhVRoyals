"""Rule selection and legal guardrails for maritime law-enforcement options.

This module selects publicly described, generic options. It does not create
authority, and it deliberately downgrades or blocks coercive options where
jurisdiction is contested or the target is a warship.
"""
from __future__ import annotations

from .config import DATA
import json

COERCIVE = {"intercept_stop", "board_inspect", "expel", "seize_detain"}
ENFORCEMENT = COERCIVE | {"warning_broadcast", "pollution_response"}

REVIEW = {
    "observe_record": "值班员 / 舰艇指挥员",
    "hail_identify": "舰艇指挥员",
    "warning_broadcast": "舰艇指挥员 / 值班室",
    "intercept_stop": "舰艇指挥员（高风险报指挥中心）",
    "board_inspect": "舰艇指挥员 + 法制审核",
    "expel": "舰艇指挥员 + 法制审核",
    "seize_detain": "海警机构负责人 + 法制 + 上级指挥",
    "monitor_warship": "海警指挥中心 + 海军/外交协调",
    "cues_communicate": "舰艇指挥员 / 编队指挥",
    "rescue": "舰艇指挥员 / 搜救中心",
    "pollution_response": "海警指挥中心 + 海事/生态环境",
    "public_evidence_package": "宣传/新闻 + 法制 + 指挥中心",
    "legal_position_brief": "法制 + 外交/宣传",
    "ship_to_ship_message": "舰艇指挥员 + 联络官",
    "third_party_observer": "指挥中心 + 外交",
    "hotline_deescalation": "指挥中心 + 外交",
    "fact_check_response": "新闻/宣传 + 法制",
    "after_action_transparency": "指挥中心 + 法制/新闻",
    "fisher_safety_notice": "海警指挥中心 + 渔业主管",
}


def load_catalog() -> tuple[list[dict], list[dict]]:
    rules = json.loads((DATA / "legal_rules.json").read_text(encoding="utf-8"))
    prohibited = json.loads((DATA / "prohibited.json").read_text(encoding="utf-8"))
    return rules, prohibited


def _zone_match(rule_zone: str, zone: str, action: str = "") -> bool:
    if rule_zone == "any":
        return True
    if zone == "eez_claim":
        return rule_zone in ("eez", "any") or action not in COERCIVE
    if zone == "disputed":
        # Non-coercive observation, hailing and rescue are lawful regardless of
        # the underlying sovereignty dispute; coercive measures are not offered.
        return action not in COERCIVE or rule_zone == "any"
    return rule_zone == zone


def _target_match(rule: dict, category: str) -> bool:
    cats = rule.get("target_categories", ["all"])
    return "all" in cats or category in cats


def _navy_filter(rule: dict) -> bool:
    if rule.get("action") in {"observe_record", "monitor_warship", "cues_communicate", "rescue", "pollution_response"}:
        return True
    return rule.get("domain") == "cognitive"


def select(
    assessment: dict,
    rules: list[dict],
    prohibited: list[dict],
    requested_actions: list[str] | None = None,
) -> dict:
    zone = assessment["zone"]["key"]
    category = assessment["primary_vessel"].get("category", "unknown")
    threat = assessment["score"]
    disputed = zone in ("disputed", "eez_claim")
    selected = []
    blocked = []
    for rule in rules:
        action = rule["action"]
        if requested_actions is not None and action not in requested_actions:
            continue
        if not _zone_match(rule.get("zone", "any"), zone, action):
            continue
        if action == "monitor_warship" and category != "navy":
            continue
        if not _target_match(rule, category):
            continue
        if not (rule.get("threat_min", 0) <= threat <= rule.get("threat_max", 100)):
            continue
        if category == "navy" and not _navy_filter(rule):
            blocked.append({"rule": rule, "reason": "军用舰艇享有主权豁免；不得登临、扣押或对其使用海警强制措施。"})
            continue
        eligibility = "recommended"
        caution = ""
        if disputed and action in COERCIVE:
            eligibility = "conditional"
            caution = "该海域法律地位或划界存在争议；强制措施须经法制、外交与上级逐案审查，优先采用监视、取证和降级手段。"
        if category in ("unknown",) and action in {"board_inspect", "seize_detain"}:
            eligibility = "conditional"
            caution = "目标身份尚未确认；必须先完成识别与船旗核验。"
        if category == "coast_guard" and action in COERCIVE:
            eligibility = "conditional"
            caution = "对外方政府执法船采取强制措施可能引发对等升级；优先通过CUES/热线与编队沟通。"
        if action == "seize_detain":
            eligibility = "conditional"
            caution = (caution + " " if caution else "") + "扣留涉及司法/行政程序、船旗国通知与领事安排，必须由有权机关决定。"
        if action == "third_party_observer" and threat < 60:
            eligibility = "available"
        if action == "pollution_response" and "pollution" not in " ".join(assessment.get("incident_behaviors", [])):
            eligibility = "available"
        selected.append({
            "rule": rule,
            "eligibility": eligibility,
            "caution": caution.strip(),
            "review": REVIEW.get(action, rule.get("authority", "按权限")),
            "domain": rule.get("domain", "physical"),
            "action": action,
        })
    order = {"recommended": 0, "conditional": 1, "available": 2}
    domain_order = {"physical": 0, "cognitive": 1}
    selected.sort(key=lambda x: (
        order[x["eligibility"]], domain_order.get(x.get("domain", "physical"), 2),
        -x["rule"].get("threat_min", 0), x["rule"]["id"],
    ))
    # De-duplicate by action (the same measure can be reachable through more
    # than one zone rule) and keep a balanced physical/cognitive shortlist.
    unique = []
    seen = set()
    for item in selected:
        if item["action"] in seen:
            continue
        seen.add(item["action"])
        unique.append(item)
    recommended_all = [x for x in unique if x["eligibility"] == "recommended"]
    conditional_all = [x for x in unique if x["eligibility"] == "conditional"]
    available_all = [x for x in unique if x["eligibility"] == "available"]
    def balanced(items, n=5):
        phys = [x for x in items if x.get("domain") == "physical"][:n]
        cog = [x for x in items if x.get("domain") == "cognitive"][:n]
        return phys + cog
    recommended = balanced(recommended_all)
    conditional = balanced(conditional_all, 4)
    available = balanced(available_all, 4)
    return {
        "zone": assessment["zone"],
        "recommended": recommended,
        "conditional": conditional,
        "available": available,
        "blocked": blocked,
        "prohibited": prohibited,
        "review_note": "规则选择是辅助建议，不构成执法命令；所有强制措施均需人类授权与法制审核。",
    }


def catalog_for_ui(rules: list[dict], prohibited: list[dict]) -> dict:
    zones = [
        {"key": "territorial", "label": "领海 0–12 nm", "count": sum(1 for r in rules if r["zone"] == "territorial")},
        {"key": "contiguous", "label": "毗连区 12–24 nm", "count": sum(1 for r in rules if r["zone"] == "contiguous")},
        {"key": "eez", "label": "专属经济区 24–200 nm", "count": sum(1 for r in rules if r["zone"] == "eez")},
        {"key": "high_seas", "label": "公海 >200 nm", "count": sum(1 for r in rules if r["zone"] == "high_seas")},
        {"key": "any", "label": "跨海域 / 认知域", "count": sum(1 for r in rules if r["zone"] == "any")},
    ]
    actions = [
        {"key": "observe_record", "label": "观察取证", "domain": "physical"},
        {"key": "hail_identify", "label": "识别喊话", "domain": "physical"},
        {"key": "warning_broadcast", "label": "警告广播", "domain": "physical"},
        {"key": "intercept_stop", "label": "拦阻停船", "domain": "physical"},
        {"key": "board_inspect", "label": "登临检查", "domain": "physical"},
        {"key": "expel", "label": "驱离", "domain": "physical"},
        {"key": "seize_detain", "label": "扣押", "domain": "physical"},
        {"key": "monitor_warship", "label": "军舰监视", "domain": "physical"},
        {"key": "cues_communicate", "label": "CUES通信", "domain": "physical"},
        {"key": "rescue", "label": "海上救助", "domain": "physical"},
        {"key": "pollution_response", "label": "污染处置", "domain": "physical"},
        {"key": "public_evidence_package", "label": "证据包发布", "domain": "cognitive"},
        {"key": "legal_position_brief", "label": "法律简报", "domain": "cognitive"},
        {"key": "ship_to_ship_message", "label": "舷对舷信息", "domain": "cognitive"},
        {"key": "third_party_observer", "label": "第三方观察", "domain": "cognitive"},
        {"key": "hotline_deescalation", "label": "热线降级", "domain": "cognitive"},
        {"key": "fact_check_response", "label": "事实更正", "domain": "cognitive"},
        {"key": "after_action_transparency", "label": "行动后报告", "domain": "cognitive"},
        {"key": "fisher_safety_notice", "label": "渔民安全通告", "domain": "cognitive"},
    ]
    return {"zones": zones, "actions": actions, "rules": rules, "prohibited": prohibited}
