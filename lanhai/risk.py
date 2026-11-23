"""Explainable, rule-based threat and escalation assessment.

The score is a transparent heuristic for a training prototype. It is not a
prediction of hostile intent and must not be used to justify force.
"""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from .geo import haversine_nm, nearest_feature, zone_for_distance, zone_record
from .tracks import position_at

ZONE_POINTS = {"territorial": 24, "contiguous": 19, "disputed": 17, "eez": 13, "eez_claim": 11, "high_seas": 5}
CATEGORY_POINTS = {
    "navy": 20, "coast_guard": 17, "unknown": 18, "fishing": 8,
    "research": 11, "merchant": 5, "sar": 3,
}
BEHAVIOR_POINTS = {
    "landing_on_feature": 18, "resupply_grounded": 16, "anchoring_in_reef": 15,
    "ais_dark": 14, "unknown_identity": 13, "close_approach": 11, "unauthorized_survey": 12,
    "dark_ship": 11, "high_speed": 9, "formation": 8, "fishing_cluster": 7,
    "warship_transit": 9, "freedom_of_navigation": 8, "media_presence": 6,
    "no_notice": 7, "no_lights": 8, "smuggling_suspected": 10, "platform_support": 3,
    "escort": 5, "routine_transit": 2, "helo_activity": 6, "low_speed_towing": 6,
    "traffic_conflict": 7, "platform_proximity": 6, "ais_intermittent": 6,
}
HISTORY_POINTS = {"低": 2, "中": 5, "高": 8, "极高": 10}
BEHAVIOR_LABELS = {
    "landing_on_feature": "登礁活动", "resupply_grounded": "向坐滩舰补给",
    "anchoring_in_reef": "礁区锚泊", "ais_dark": "AIS关闭", "unknown_identity": "身份不明",
    "close_approach": "近距离接近", "unauthorized_survey": "未经许可调查",
    "dark_ship": "关闭灯光", "high_speed": "高速航行", "formation": "编队协同",
    "fishing_cluster": "渔船聚集", "warship_transit": "军舰通过",
    "freedom_of_navigation": "航行自由行动", "media_presence": "媒体伴随",
    "no_notice": "未发布通告", "no_lights": "无航行灯", "smuggling_suspected": "疑似走私",
    "platform_support": "平台补给", "escort": "护航", "routine_transit": "常规通过",
    "helo_activity": "舰载机活动", "low_speed_towing": "低速拖曳",
    "traffic_conflict": "航道冲突", "platform_proximity": "接近平台",
    "ais_intermittent": "AIS间歇关闭",
}
TIER_META = [
    (82, "严重", "severe", "#ff5a4f"),
    (66, "高", "high", "#f08a4b"),
    (46, "较高", "elevated", "#e8b45a"),
    (26, "关注", "attention", "#48b7c8"),
    (0, "低", "low", "#6f9e86"),
]


def tier_for(score: float) -> tuple[str, str, str]:
    for threshold, label, key, color in TIER_META:
        if score >= threshold:
            return label, key, color
    return "低", "low", "#6f9e86"


def _nearest_weather(weather: dict, lat: float, lon: float) -> dict:
    points = weather.get("points", []) if weather else []
    best, best_d = None, None
    for p in points:
        d = haversine_nm((lat, lon), (float(p["lat"]), float(p["lon"])))
        if best_d is None or d < best_d:
            best, best_d = p, d
    if not best:
        return {"wave_height_m": 1.5, "wave_direction_deg": 45, "wave_period_s": 6, "sst_c": 28, "distance_nm": None}
    return {**best.get("current", {}), "name": best.get("name"), "distance_nm": round(best_d or 0, 1)}


def _linked_posts(incident: dict, posts: Iterable[dict], narratives: dict) -> list[dict]:
    fids = {incident.get("feature_id")} | {v for v in incident.get("vessel_ids", [])}
    out = []
    for p in posts:
        if set(p.get("feature_ids", [])) & fids or set(p.get("vessel_ids", [])) & fids:
            out.append(p)
    return out


def assess(
    incident: dict,
    features: list[dict],
    vessels: dict[str, dict],
    tracks: dict[str, dict],
    weather: dict,
    posts: list[dict],
    narratives: list[dict],
    sources: dict[str, dict],
    when: datetime | None = None,
) -> dict:
    feature = next((f for f in features if f["id"] == incident.get("feature_id")), None)
    primary = vessels.get(incident.get("primary_vessel_id", "")) or next(
        (vessels[v] for v in incident.get("vessel_ids", []) if v in vessels), None
    )
    if not primary:
        raise ValueError("incident has no known primary vessel")
    track = tracks.get(primary["id"], {})
    when = when or datetime.fromisoformat(incident["started_at"])
    pos = position_at(track, when) if track else {}
    if not pos:
        pos = {"lat": feature["lat"] if feature else 10.0, "lon": feature["lon"] if feature else 114.0}
    if feature:
        dist = haversine_nm((pos["lat"], pos["lon"]), (float(feature["lat"]), float(feature["lon"])))
        zone = zone_for_distance(feature, dist)
    else:
        dist = None
        zone = "high_seas"
    zrec = zone_record(zone, feature, dist)
    category = primary.get("category", "unknown")

    behaviors = list(incident.get("behaviors", []))
    bpoints = min(30, sum(BEHAVIOR_POINTS.get(b, 4) for b in behaviors))
    zpoints = ZONE_POINTS.get(zone, 6)
    cpoints = CATEGORY_POINTS.get(category, 10)
    if dist is None:
        ppoints = 0
    elif dist <= 2:
        ppoints = 16
    elif dist <= 6:
        ppoints = 12
    elif dist <= 12:
        ppoints = 8
    elif dist <= 24:
        ppoints = 4
    else:
        ppoints = 1
    epoints = min(8, float(incident.get("evidence_count", 0)) * 1.0)
    hpoints = HISTORY_POINTS.get(incident.get("sensitivity", "中"), 4)
    linked = _linked_posts(incident, posts, {n["id"]: n for n in narratives})
    nar_ids = sorted({nid for p in linked for nid in p.get("narrative_ids", [])})
    nar_volume = sum(next((n.get("volume", 0) for n in narratives if n["id"] == nid), 0) for nid in nar_ids)
    avg_tone = round(sum(p.get("tone", 0) for p in linked) / max(len(linked), 1), 2)
    npoints = min(6, len(linked) * 1.2 + max(0, -avg_tone) * 4 + min(2, nar_volume / 40))
    wx = _nearest_weather(weather, pos["lat"], pos["lon"])
    wave = float(wx.get("wave_height_m") or 0)
    wpoints = min(4, max(0, (wave - 1.5) * 2.2))
    raw = zpoints + cpoints + bpoints + ppoints + epoints + hpoints + npoints + wpoints
    score = round(min(100.0, max(0.0, raw)), 1)
    tier, tier_key, color = tier_for(score)

    reliability = [sources.get(s, {}).get("reliability", 0.5) for s in incident.get("source_ids", [])]
    base_conf = float(primary.get("confidence", 0.6))
    confidence = round(100 * (0.45 * base_conf + 0.35 * (sum(reliability) / max(len(reliability), 1)) + 0.20 * min(1, len(linked) / 4 + epoints / 10)), 0)
    if not pos.get("ais", True):
        confidence = max(25, confidence - 12)
    confidence = int(max(20, min(98, confidence)))

    escalation = round(min(100, (
        (28 if zone in ("territorial", "disputed") else 20 if zone == "contiguous" else 12)
        + min(28, bpoints * 0.9)
        + (16 if category in ("navy", "unknown") else 10 if category == "coast_guard" else 5)
        + (10 if dist is not None and dist < 6 else 4 if dist is not None and dist < 24 else 0)
        + (8 if wave >= 3 else 3 if wave >= 2 else 0)
        + (8 if category == "navy" else 0)
    )), 1)

    narrative_pressure = round(min(100, len(linked) * 10 + max(0, -avg_tone) * 45 + min(20, nar_volume / 3)), 0)

    factors = [
        {"key": "zone", "label": "海域法律敏感度", "points": zpoints, "max": 24,
         "detail": zrec["label"] + ("（主张性）" if zrec["claim_based"] else "")},
        {"key": "target", "label": "目标类型", "points": cpoints, "max": 20,
         "detail": {"navy": "军用舰艇（执法豁免）", "coast_guard": "外方政府执法船", "unknown": "身份不明",
                    "fishing": "渔船", "research": "调查船", "merchant": "商船"}.get(category, category)},
        {"key": "behavior", "label": "行为异常度", "points": round(bpoints, 1), "max": 30,
         "detail": "、".join(BEHAVIOR_LABELS.get(b, b) for b in behaviors) or "常规航行"},
        {"key": "proximity", "label": "距敏感岛礁距离", "points": ppoints, "max": 16,
         "detail": f"{dist:.1f} 海里" if dist is not None else "未知"},
        {"key": "evidence", "label": "证据充分度", "points": round(epoints, 1), "max": 8,
         "detail": f"{incident.get('evidence_count', 0)} 项证据"},
        {"key": "history", "label": "历史敏感度", "points": hpoints, "max": 10,
         "detail": incident.get("sensitivity", "中")},
        {"key": "narrative", "label": "叙事压力", "points": round(npoints, 1), "max": 6,
         "detail": f"{len(linked)} 条关联报道，平均语调 {avg_tone:+.2f}"},
        {"key": "weather", "label": "海况风险", "points": round(wpoints, 1), "max": 4,
         "detail": f"浪高 {wave:.1f} m"},
    ]

    if category == "navy":
        focus = "监视伴航、CUES通信、外交与法律叙事；不得登临扣押"
    elif tier_key in ("severe", "high"):
        focus = "证据固定、法律核验、安全拦阻/驱离、同步公共沟通"
    elif tier_key == "elevated":
        focus = "识别喊话、跟踪监视、法律评估、预防性沟通"
    else:
        focus = "常态监视、信息核验、避免误判"

    summary = (
        f"{primary['name']}（{primary.get('flag')}，{category}）位于{feature['name_zh'] if feature else '南海'}附近"
        f"{f'{dist:.1f}海里' if dist is not None else ''}，判定海域为{zrec['label']}；"
        f"综合威胁度{score}（{tier}），主要驱动为{max(factors, key=lambda x: x['points'])['label']}。"
    )
    return {
        "incident_id": incident["id"],
        "score": score, "tier": tier, "tier_key": tier_key, "color": color,
        "confidence": confidence, "escalation_risk": escalation,
        "narrative_pressure": int(narrative_pressure),
        "zone": zrec, "distance_nm": round(dist, 1) if dist is not None else None,
        "position": pos, "feature": feature, "primary_vessel": primary,
        "factors": factors, "focus": focus, "summary": summary,
        "linked_posts": linked, "narrative_ids": nar_ids,
        "avg_tone": avg_tone, "weather": wx,
        "incident_behaviors": behaviors,
        "ais_on": bool(pos.get("ais", True)),
        "generated_at": (when.isoformat(timespec="minutes")),
        "method": "透明加权启发式（海域24/目标20/行为30/距离16/证据8/历史10/叙事6/海况4，上限100）",
        "caveat": "威胁度是辅助排序，不是敌意预测，也不构成使用武力的依据。",
    }
