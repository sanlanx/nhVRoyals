"""Joint physical / cognitive action-plan generator.

The output is a human-reviewable staff product. It deliberately pairs every
physical action with an attributable, evidence-based communication action, and
blocks disinformation or covert influence practices.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta
from typing import Iterable

from .config import CST, DISCLAIMER

ACTION_LABELS = {
    "observe_record": "观察取证", "hail_identify": "识别喊话", "warning_broadcast": "警告广播",
    "intercept_stop": "拦阻停船", "board_inspect": "登临检查", "expel": "驱离",
    "seize_detain": "扣押", "monitor_warship": "军舰监视", "cues_communicate": "CUES通信",
    "rescue": "海上救助", "pollution_response": "污染处置",
    "public_evidence_package": "证据包发布", "legal_position_brief": "法律简报",
    "ship_to_ship_message": "舷对舷信息", "third_party_observer": "第三方观察",
    "hotline_deescalation": "热线降级", "fact_check_response": "事实更正",
    "after_action_transparency": "行动后报告", "fisher_safety_notice": "渔民安全通告",
}

PHASES = [
    {"id": "P0", "name": "情报准备", "code": "PREP", "start_min": -360, "end_min": 0,
     "objective": "复核目标、海域、法律与舆情基线，明确授权链。"},
    {"id": "P1", "name": "发现识别", "code": "DETECT", "start_min": 0, "end_min": 15,
     "objective": "多源交叉识别，建立可审计证据链。"},
    {"id": "P2", "name": "法律核验", "code": "LEGAL", "start_min": 15, "end_min": 30,
     "objective": "确认海域法律属性、目标身份与可选措施边界。"},
    {"id": "P3", "name": "物理域执法", "code": "PHYSICAL", "start_min": 30, "end_min": 120,
     "objective": "以最小必要强度实现现场控制与安全。"},
    {"id": "P4", "name": "认知域同步", "code": "COGNITIVE", "start_min": 30, "end_min": 180,
     "objective": "以可核验事实、法律依据与多语种信息降低误判、维护合法性。"},
    {"id": "P5", "name": "稳定降级", "code": "STABILIZE", "start_min": 120, "end_min": 360,
     "objective": "建立热线、观察与撤离机制，防止升级。"},
    {"id": "P6", "name": "评估复盘", "code": "ASSESS", "start_min": 360, "end_min": 1440,
     "objective": "评估效果、公开透明报告、修正规则与训练。"},
]

PAIRING = {
    "observe_record": ["public_evidence_package", "legal_position_brief"],
    "hail_identify": ["ship_to_ship_message", "public_evidence_package"],
    "warning_broadcast": ["ship_to_ship_message", "public_evidence_package", "hotline_deescalation"],
    "intercept_stop": ["ship_to_ship_message", "public_evidence_package", "hotline_deescalation"],
    "board_inspect": ["legal_position_brief", "public_evidence_package", "after_action_transparency"],
    "expel": ["public_evidence_package", "legal_position_brief", "hotline_deescalation"],
    "seize_detain": ["legal_position_brief", "third_party_observer", "after_action_transparency"],
    "monitor_warship": ["ship_to_ship_message", "legal_position_brief", "hotline_deescalation"],
    "cues_communicate": ["ship_to_ship_message", "hotline_deescalation"],
    "rescue": ["public_evidence_package", "fisher_safety_notice"],
    "pollution_response": ["public_evidence_package", "fisher_safety_notice", "after_action_transparency"],
}

TASKS = {
    "observe_record": [
        ("建立双源跟踪与证据链", "雷达/AIS/光电交叉定位，固定时间戳、坐标、航向、航速、舷号与行为；每15分钟生成一次证据哈希。", "海警舰艇 / 证据组", 30, 45, "值班员", "四级证据链完整率100%"),
    ],
    "hail_identify": [
        ("VHF 16频道识别喊话", "使用标准海事英语与目标语言，要求说明船名、船旗、目的、航向；全程录音并记录回复。", "海警舰艇 / 联络官", 35, 15, "舰艇指挥员", "完成身份核验或记录拒答"),
    ],
    "warning_broadcast": [
        ("警告与航路管制广播", "明确告知目标已接近敏感海域、要求其改变航向；同步发布航行警告，避免影响商船。", "海警舰艇 / 值班室", 45, 20, "舰艇指挥员", "目标航向改变或记录拒止"),
    ],
    "intercept_stop": [
        ("安全拦阻与要求停船", "按COLREG选择安全拦截几何，保持避碰余量，不得横越船首；以灯光、汽笛、VHF多手段要求停船。", "海警舰艇 / 小艇组", 55, 30, "指挥员+法制", "目标停船或保持安全跟踪"),
    ],
    "board_inspect": [
        ("登临检查与取证", "出示证件、说明范围、保障人员安全；核查船籍、许可、渔获/货物、作业日志；同步录音录像。", "登临组 / 法制员", 85, 60, "指挥员+法制", "检查笔录与证据链完整"),
    ],
    "expel": [
        ("依法驱离", "选择安全航向与最低必要强度，为人员留出撤离通道；不得对非军用船舶使用致命武力；全程取证。", "海警舰艇 / 编队", 70, 45, "指挥员+法制", "目标离开敏感海域且无伤亡"),
    ],
    "seize_detain": [
        ("扣押与程序启动", "在充分证据与法制审查基础上控制船舶/人员，制作扣押清单，通知船旗国并启动司法/行政程序。", "海警机构 / 法制 / 司法", 100, 90, "机构负责人+上级", "程序合法、人员权利保障"),
    ],
    "monitor_warship": [
        ("军舰监视伴航", "保持安全距离，按CUES通信，不阻碍航行；不实施登临、扣押或火控照射；记录舰名、舷号、航迹与舰载机活动。", "海警舰艇 / 海军联络", 35, 90, "指挥中心", "全程安全、无危险机动"),
    ],
    "cues_communicate": [
        ("CUES海上意外相遇通信", "使用标准信号与频道表明意图，确认对方意图，建立安全距离与脱离程序。", "舰艇指挥员 / 联络官", 35, 20, "舰艇指挥员", "完成双向意图确认"),
    ],
    "rescue": [
        ("海上人命救助", "与RCC协调，优先救助遇险人员；设置警戒区，防止次生事故；记录救助过程。", "海警舰艇 / RCC", 30, 120, "舰艇指挥员", "人员获救/移交并完成记录"),
    ],
    "pollution_response": [
        ("污染源控制与取样", "先控制污染源、救助人员，再依法取样、拍照、封存证据；跨部门通报海事/生态环境部门。", "海警 / 海事 / 环境", 40, 90, "指挥中心", "污染控制、样本链完整"),
    ],
}

COG_TASKS = {
    "public_evidence_package": [
        ("发布双语事实卡（30分钟窗口）", "发布时间、坐标、目标、行为、法律依据与原始影像；标注不确定性；同步英文/目标语言版本；避免剪辑误导。", "宣传/新闻 + 法制", 45, 45, "法制会签", "事实卡可被第三方核验"),
    ],
    "legal_position_brief": [
        ("法律立场与技术简报", "并列呈现UNCLOS、国内法与各方立场；说明海域法律属性与执法边界；附官方文本链接。", "法制 + 外交/宣传", 60, 90, "法制审核", "法律问答覆盖主要争议点"),
    ],
    "ship_to_ship_message": [
        ("舷对舷多语种信息传递", "用标准海事用语说明意图、安全建议与下一步动作；避免侮辱、威胁与政治口号；全程录音。", "舰艇 / 联络官", 35, 15, "舰艇指挥员", "目标确认收到信息"),
    ],
    "third_party_observer": [
        ("邀请第三方观察", "邀请中立媒体、学者或地区机制观察关键节点；明确安全边界与保密范围；不选择性展示。", "指挥中心 + 外交", 120, 240, "指挥中心+外交", "至少1个第三方接受并到场/远程观察"),
    ],
    "hotline_deescalation": [
        ("启动热线与降级沟通", "通过既有热线/外交渠道说明意图、提出脱离接触方案；为对方保留降级空间；记录共识。", "指挥中心 + 外交", 35, 20, "指挥中心", "建立直接沟通并降低现场速度"),
    ],
    "fact_check_response": [
        ("虚假信息事实更正", "以原始影像、AIS时间线与法律文本回应；不攻击个人、不泄露隐私、不使用机器人放大。", "新闻/宣传 + 法制", 90, 60, "法制会签", "更正内容被至少2家独立来源引用"),
    ],
    "after_action_transparency": [
        ("行动后透明报告", "公开事实、法律依据、证据、人员与环境影响、不确定性及改进措施；承认执法过错并启动纠正。", "指挥中心 + 法制/新闻", 360, 120, "指挥中心", "报告发布并进入复盘"),
    ],
    "fisher_safety_notice": [
        ("渔民安全与航行通告", "用渔民可理解的语言发布避风、避让、救助电话与安全航线；不制造恐慌、不利用通知改变现状。", "海警 + 渔业主管", 45, 30, "值班员", "通告覆盖相关作业船队"),
    ],
}


def _task(tid, phase, domain, title, detail, owner, offset, duration, gate, success, legal="", evidence=None, risk="中", action=""):
    return {
        "id": tid, "phase": phase, "domain": domain, "title": title, "detail": detail,
        "owner": owner, "offset_min": offset, "duration_min": duration,
        "gate": gate, "success": success, "legal_basis": legal,
        "evidence": evidence or [], "risk": risk, "status": "planned", "action": action,
    }


def _selected_rule_map(legal_package: dict) -> dict[str, dict]:
    out = {}
    for key in ("recommended", "conditional", "available"):
        for item in legal_package.get(key, []):
            out.setdefault(item["action"], item)
    return out


def generate_plan(
    incident: dict,
    assessment: dict,
    legal_package: dict,
    selected_actions: Iterable[str] | None = None,
    options: dict | None = None,
    actor: str = "staff",
) -> dict:
    options = options or {}
    rule_map = _selected_rule_map(legal_package)
    if selected_actions:
        selected = [a for a in selected_actions if a]
    else:
        selected = [x["action"] for x in legal_package.get("recommended", [])][:3]
        selected += [x["action"] for x in legal_package.get("recommended", []) if x["domain"] == "cognitive"][:2]
        selected = list(dict.fromkeys(selected))
    if not selected:
        selected = ["observe_record", "public_evidence_package"]

    physical = [a for a in selected if a in TASKS]
    cognitive = [a for a in selected if a in COG_TASKS]
    for action in physical:
        for pair in PAIRING.get(action, []):
            if pair not in cognitive:
                cognitive.append(pair)
    if not cognitive:
        cognitive = ["public_evidence_package", "legal_position_brief"]
    if not physical:
        physical = ["observe_record"]
        if "public_evidence_package" not in cognitive:
            cognitive.append("public_evidence_package")

    start = datetime.fromisoformat(incident["started_at"])
    tasks = []
    # baseline staff work
    tasks += [
        _task("T-P0-01", "P0", "fusion", "复核情报与证据基线", "核对目标身份、历史行为、海域坐标与来源可靠性；标记情报缺口。", "情报/证据组", -120, 60, "值班员", "情报基线表完成", evidence=["来源清单", "航迹快照"]),
        _task("T-P0-02", "P0", "fusion", "确认授权链与角色", "确认指挥员、法制、宣传、外交值班与审批路径；预置降级方案。", "指挥中心", -60, 30, "指挥员", "授权链与联系人确认", evidence=["值班表", "授权记录"]),
        _task("T-P1-01", "P1", "physical", "多源识别与跟踪", "雷达/AIS/光电/目视交叉验证；识别船名、舷号、船旗、船型与行为。", "海警舰艇", 0, 15, "值班员", "目标身份置信度≥80%", evidence=["AIS", "雷达", "光电"]),
        _task("T-P1-02", "P1", "fusion", "建立哈希证据时间线", "对影像、录音、航迹截图计算SHA-256并写入审计链；保留原始文件。", "证据组", 5, 10, "值班员", "证据哈希与时间线完整", evidence=["原始文件", "哈希清单"]),
        _task("T-P2-01", "P2", "fusion", "法制审查海域与目标身份", "复核岛礁法律属性、距离、目标类别、船旗国与豁免情形；确认可用措施与禁止事项。", "法制部门", 15, 15, "法制", "法律审查单签署", evidence=["法律审查单", "UNCLOS/国内法条文"]),
        _task("T-P2-02", "P2", "fusion", "生成行动卡与降级预案", "为每项物理行动配置证据、通信、认知同步与撤离条件；设置升级/降级触发点。", "指挥中心/参谋", 20, 10, "指挥员", "行动卡与降级表完成", evidence=["行动卡", "降级表"]),
    ]
    for i, action in enumerate(physical):
        info = rule_map.get(action, {})
        rule = info.get("rule", {})
        for j, (title, detail, owner, offset, duration, gate, success) in enumerate(TASKS[action]):
            tasks.append(_task(
                f"T-P3-{i+1:02d}-{j+1:02d}", "P3", "physical", title, detail, owner,
                offset, duration, gate, success,
                legal="；".join(rule.get("legal_basis", [])),
                evidence=rule.get("evidence", []),
                risk="高" if action in ("intercept_stop", "board_inspect", "expel", "seize_detain") else "中",
                action=action,
            ))
    for i, action in enumerate(cognitive):
        info = rule_map.get(action, {})
        rule = info.get("rule", {})
        for j, (title, detail, owner, offset, duration, gate, success) in enumerate(COG_TASKS[action]):
            tasks.append(_task(
                f"T-P4-{i+1:02d}-{j+1:02d}", "P4", "cognitive", title, detail, owner,
                offset, duration, gate, success,
                legal="；".join(rule.get("legal_basis", [])),
                evidence=rule.get("evidence", []), risk="低", action=action,
            ))
    tasks += [
        _task("T-P5-01", "P5", "fusion", "态势稳定评估", "复核目标位置、航向、AIS状态、人员安全与商船流量；确认是否需要进一步降级。", "指挥中心", 120, 30, "指挥员", "态势稳定/降级条件满足", evidence=["态势快照", "热线记录"]),
        _task("T-P5-02", "P5", "cognitive", "热线复核与撤离安排", "通过热线确认双方意图与脱离程序；为渔船/商船提供安全航线。", "指挥中心/外交", 150, 30, "指挥中心", "双方确认脱离", evidence=["通话记录", "航行警告"]),
        _task("T-P6-01", "P6", "fusion", "行动后透明报告", "汇总事实、法律依据、证据、人员与环境影响、第三方反馈与改进项。", "指挥中心/法制/宣传", 360, 120, "指挥中心", "报告发布并归档", evidence=["行动日志", "证据清单", "评估数据"]),
        _task("T-P6-02", "P6", "fusion", "复盘与规则修正", "评估物理效果、认知效果、合法性与升级风险；将经验写入规则库与训练场景。", "联合复盘组", 480, 120, "指挥员", "复盘报告与改进清单", evidence=["评估报告", "规则修订建议"]),
    ]

    # compute timeline
    for t in tasks:
        st = start + timedelta(minutes=int(t["offset_min"]))
        en = st + timedelta(minutes=int(t["duration_min"]))
        t["start"] = st.isoformat(timespec="minutes")
        t["end"] = en.isoformat(timespec="minutes")
        t["phase_name"] = next(p["name"] for p in PHASES if p["id"] == t["phase"])

    # legal eligibility labels, propagated from the selected rule to its tasks
    for t in tasks:
        t["eligibility"] = "recommended"
    for t in tasks:
        info = rule_map.get(t.get("action", ""), {})
        if info.get("eligibility") == "conditional":
            t["eligibility"] = "conditional"
            t["caution"] = info.get("caution", "")

    physical_effect = min(96, 32 + len(physical) * 9 + (8 if any(a in ("intercept_stop", "expel") for a in physical) else 0))
    cognitive_effect = min(96, 30 + len(cognitive) * 10 + (8 if "third_party_observer" in cognitive else 0) + (5 if "public_evidence_package" in cognitive else 0))
    legitimacy = 60
    if "legal_position_brief" in cognitive:
        legitimacy += 10
    if "public_evidence_package" in cognitive:
        legitimacy += 9
    if "third_party_observer" in cognitive:
        legitimacy += 9
    if assessment["zone"]["claim_based"] and any(a in ("expel", "seize_detain") for a in physical):
        legitimacy -= 12
    if "hotline_deescalation" in cognitive:
        legitimacy += 5
    legitimacy = max(25, min(98, legitimacy))
    coherence = min(98, 58 + 7 * len(physical) + 5 * len(cognitive) + (10 if "public_evidence_package" in cognitive else 0))
    escalation = max(5, min(98, assessment["escalation_risk"] + 7 * len([a for a in physical if a in ("intercept_stop", "board_inspect", "expel", "seize_detain")]) - 7 * ("hotline_deescalation" in cognitive) - 5 * ("third_party_observer" in cognitive)))
    synergy = round(max(0, min(100, 0.34 * physical_effect + 0.24 * cognitive_effect + 0.21 * legitimacy + 0.21 * coherence - 0.22 * escalation)), 1)
    amplification = round(max(1.0, min(1.65, synergy / max(20.0, physical_effect * 0.72))), 2)

    metrics = [
        {"key": "legal_compliance", "label": "法律合规率", "target": 100, "value": 100 if legitimacy >= 75 else 92, "unit": "%"},
        {"key": "evidence_closure", "label": "证据闭环率", "target": 95, "value": 96 if "public_evidence_package" in cognitive else 82, "unit": "%"},
        {"key": "info_lag", "label": "信息—行动时差", "target": 30, "value": 25 if "public_evidence_package" in cognitive else 65, "unit": "min"},
        {"key": "narrative_coherence", "label": "叙事一致性", "target": 85, "value": coherence, "unit": "分"},
        {"key": "third_party", "label": "第三方引用/观察", "target": 3, "value": 3 if "third_party_observer" in cognitive else 1, "unit": "项"},
        {"key": "deescalation", "label": "局势降级概率", "target": 60, "value": max(20, min(90, 100 - escalation)), "unit": "%"},
    ]

    fusion = [
        {"id": "FX-01", "name": "证据先行", "detail": "每项物理行动产生不可抵赖的证据包；认知行动只使用同一证据包，避免“先定性、后找证据”。"},
        {"id": "FX-02", "name": "同钟同步", "detail": "物理动作与信息发布共享同一时间轴；关键节点信息延迟不超过30分钟。"},
        {"id": "FX-03", "name": "单一事实卡", "detail": "指挥、法制、宣传共用一版经过审核的双语事实卡，禁止多口径。"},
        {"id": "FX-04", "name": "反馈回路", "detail": "舆情监测结果回流至现场指挥，必要时降低物理强度、增加第三方观察。"},
        {"id": "FX-05", "name": "法律闸门", "detail": "登临、驱离、扣押前必须通过法制与授权闸门；争议海域强制措施默认降级。"},
        {"id": "FX-06", "name": "降级阶梯", "detail": "监视→喊话→警告→拦阻→登临→驱离→扣押；每一级都配置脱离与热线方案。"},
    ]

    effect_chain = [
        {"stage": "物理动作", "value": physical[0] if physical else "observe_record", "effect": "形成现场事实与证据"},
        {"stage": "证据固化", "value": "hash-chain", "effect": "提高可核验性与法律可信度"},
        {"stage": "认知同步", "value": "public_evidence_package" if "public_evidence_package" in cognitive else cognitive[0], "effect": "降低误判、压缩虚假叙事空间"},
        {"stage": "合法性累积", "value": f"{legitimacy}/100", "effect": "增强第三方接受度与地区话语权"},
        {"stage": "降级/稳定", "value": f"escalation={escalation}", "effect": "把执法效果转化为可持续秩序"},
    ]

    summary = (
        f"围绕“{incident['title']}”，以{assessment['zone']['label']}为法律背景，"
        f"物理域选择{'、'.join(ACTION_LABELS.get(a, a) for a in physical)}，"
        f"认知域同步{'、'.join(ACTION_LABELS.get(a, a) for a in cognitive)}；"
        f"通过证据先行、同钟同步与法律闸门，把现场执法效果转化为可验证的合法性叙事，"
        f"预计综合协同指数{synergy}，升级风险{escalation}。"
    )

    plan_id = "PLAN-" + datetime.now(CST).strftime("%Y%m%d-%H%M") + "-" + uuid.uuid4().hex[:4].upper()
    plan = {
        "id": plan_id, "incident_id": incident["id"], "incident_title": incident["title"],
        "created_at": datetime.now(CST).isoformat(timespec="seconds"), "created_by": actor,
        "status": "draft", "version": 1,
        "objective": options.get("objective") or "以最小必要强度控制现场、固定证据、降低误判，并通过可核验公共沟通维护执法合法性。",
        "assumptions": [
            "现场目标身份与航迹由多源交叉验证；AIS可能关闭或伪造。",
            "海域法律属性按公开资料与UNCLOS简化分类，最终以法制审查为准。",
            "行动受天气、海况与人员安全约束；恶劣海况下自动降级。",
            "认知行动只使用可公开、可核验、可归因的信息。",
        ],
        "intelligence_gaps": [
            "目标船舶真实船旗与所有权链尚未完全核实。",
            "岛礁法律属性与划界立场存在争议，需外交/法制确认。",
            "现场视频完整性不足，需原始长镜头与第三方观察。",
            "气象预报存在不确定性，台风路径需官方确认。",
        ],
        "constraints": [
            "不得对非军用船舶使用致命武力；武力必须是最后手段且符合比例原则。",
            "不得对军用舰艇实施登临、扣押；应通过监视、CUES与外交渠道处理。",
            "不得散布虚假信息、运营隐蔽账号、针对记者或家属。",
            "不得以救助为名改变主权现状；搜救保持人道中立。",
            "所有强制措施必须经过法制审核与人类授权；观察员角色只读。",
        ],
        "selected_actions": {"physical": physical, "cognitive": cognitive},
        "action_details": [
            {"action": a, "domain": "physical", "eligibility": rule_map.get(a, {}).get("eligibility", "recommended"),
             "caution": rule_map.get(a, {}).get("caution", "")} for a in physical
        ] + [
            {"action": a, "domain": "cognitive", "eligibility": rule_map.get(a, {}).get("eligibility", "recommended"),
             "caution": rule_map.get(a, {}).get("caution", "")} for a in cognitive
        ],
        "phases": PHASES, "tasks": tasks,
        "decision_gates": [
            {"gate": "G1", "name": "法制审核", "when": "登临、驱离、扣押前", "owner": "法制部门", "condition": "法律依据、海域属性、目标身份、证据充分性均确认。"},
            {"gate": "G2", "name": "指挥员授权", "when": "拦阻、警告升级前", "owner": "指挥员", "condition": "现场安全、比例原则、降级方案与增援可用。"},
            {"gate": "G3", "name": "上级/外交会签", "when": "扣押、军舰近距离对峙、争议海域强制措施前", "owner": "上级指挥 + 外交", "condition": "风险评估、船旗国通知、地区影响与退出策略。"},
            {"gate": "G4", "name": "降级触发", "when": "出现人员伤亡、碰撞风险、商船受阻或局势失控", "owner": "指挥员", "condition": "立即降低物理强度，启动热线与救助。"},
        ],
        "fusion_mechanisms": fusion, "effect_chain": effect_chain,
        "effects": {
            "physical_effect": physical_effect, "cognitive_effect": cognitive_effect,
            "legitimacy": legitimacy, "coherence": coherence,
            "escalation_risk": escalation, "synergy_index": synergy, "amplification": amplification,
            "interpretation": "协同指数不是作战胜率，而是“执法效果×合法性×叙事一致性÷升级风险”的辅助比较指标。",
        },
        "metrics": metrics,
        "summary": summary,
        "disclaimer": DISCLAIMER,
        "synthetic": True,
    }
    # User-specific brief / constraints are additive; they never remove the
    # hard guardrails above. The task compiler may already have filtered actions.
    extra_constraints = [str(x) for x in (options.get("constraints") or []) if x]
    plan["constraints"] = list(dict.fromkeys(plan["constraints"] + extra_constraints))
    plan["user_brief"] = options.get("user_brief")
    plan["language"] = options.get("language", "zh")
    plan["risk_tolerance"] = options.get("risk_tolerance", "中")
    plan["time_window_hours"] = int(options.get("time_window_hours") or 24)
    plan["timeline_note"] = (
        f"用户任务窗口 {plan['time_window_hours']} 小时；所有阶段可在授权后压缩，"
        "但法制审核、证据固定与热线降级不得省略。"
    )
    return plan


def plan_markdown(plan: dict, incident: dict | None = None) -> str:
    lines = [
        f"# {plan['id']} · {plan['incident_title']}",
        "",
        f"- 状态：**{plan['status']}**",
        f"- 生成时间：{plan['created_at']}",
        f"- 生成角色：{plan['created_by']}",
        f"- 事件：{plan['incident_id']}",
        "",
        "## 目标",
        plan["objective"],
        "",
        "## 摘要",
        plan["summary"],
        "",
        "## 双域行动",
        f"- 物理域：{'、'.join(plan['selected_actions']['physical'])}",
        f"- 认知域：{'、'.join(plan['selected_actions']['cognitive'])}",
        "",
        "## 阶段与任务",
    ]
    for phase in plan["phases"]:
        lines.append(f"### {phase['id']} {phase['name']}（{phase['start_min']} ~ {phase['end_min']} min）")
        lines.append(phase["objective"])
        for t in [x for x in plan["tasks"] if x["phase"] == phase["id"]]:
            lines.append(f"- **{t['title']}**（{t['domain']}，{t['start']} → {t['end']}，{t['owner']}）")
            lines.append(f"  - {t['detail']}")
            if t.get("legal_basis"):
                lines.append(f"  - 法律依据：{t['legal_basis']}")
            if t.get("gate") and t["gate"] not in ("none", "值班员"):
                lines.append(f"  - 闸门：{t['gate']}")
        lines.append("")
    lines += ["## 决策闸门"]
    for g in plan["decision_gates"]:
        lines.append(f"- **{g['gate']} {g['name']}**：{g['when']} / {g['owner']} / {g['condition']}")
    lines += ["", "## 双域融合机制"]
    for f in plan["fusion_mechanisms"]:
        lines.append(f"- **{f['name']}**：{f['detail']}")
    lines += ["", "## 效果评估"]
    e = plan["effects"]
    lines += [
        f"- 物理效果：{e['physical_effect']}/100",
        f"- 认知效果：{e['cognitive_effect']}/100",
        f"- 合法性：{e['legitimacy']}/100",
        f"- 一致性：{e['coherence']}/100",
        f"- 升级风险：{e['escalation_risk']}/100",
        f"- 协同指数：{e['synergy_index']}/100",
        f"- 效果放大系数：{e['amplification']}×",
        "",
        "## 约束与禁止事项",
    ]
    for c in plan["constraints"]:
        lines.append(f"- {c}")
    lines += ["", "## 情报缺口", *[f"- {x}" for x in plan["intelligence_gaps"]], "", "---", plan["disclaimer"]]
    return "\n".join(lines)
