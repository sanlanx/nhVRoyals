"""Dataset integrity, provenance and freshness validation.

The validator checks what can be checked locally: schema, IDs, coordinates,
references, source IDs, hash of mirrored legal documents and data age. It does
not claim that a public source is politically neutral or legally authoritative.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from .config import CST, DATA, STATIC, now

VALID_TYPES = {"island", "cay", "reef", "atoll", "shoal", "bank", "submerged"}
VALID_CATEGORIES = {"coast_guard", "navy", "fishing", "research", "merchant", "unknown", "sar"}
VALID_ZONES = {"territorial", "contiguous", "eez", "high_seas", "any"}


def _parse(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def _age_hours(value) -> float | None:
    dt = _parse(value)
    if not dt:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return round((now() - dt).total_seconds() / 3600, 1)


def dataset_version() -> dict:
    files = []
    root = DATA
    for p in sorted(root.glob("*.json")):
        if p.name in ("osm_raw.json",):
            continue
        raw = p.read_bytes()
        files.append({"file": p.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    bucket = json.dumps(files, sort_keys=True).encode("utf-8")
    return {
        "version": "sha256:" + hashlib.sha256(bucket).hexdigest()[:20],
        "generated_at": now().isoformat(timespec="seconds"),
        "files": files,
    }


def validate(data) -> dict:
    issues: list[dict] = []

    def issue(sev, collection, record_id, message):
        issues.append({"severity": sev, "collection": collection, "id": record_id, "message": message})

    source_ids = {s["id"] for s in data.sources}
    country_ids = {c["id"] for c in data.countries}
    feature_ids = {f["id"] for f in data.features}
    vessel_ids = {v["id"] for v in data.vessels}
    class_ids = {c["id"] for c in data.vessel_classes}

    # features
    seen = set()
    for f in data.features:
        fid = f.get("id")
        if not fid or fid in seen:
            issue("error", "features", fid, "缺失或重复 id")
        seen.add(fid)
        if not f.get("name_zh") or not f.get("name_en"):
            issue("error", "features", fid, "缺少中英文名称")
        if not (-90 <= float(f.get("lat", 999)) <= 90 and -180 <= float(f.get("lon", 999)) <= 180):
            issue("error", "features", fid, "坐标越界")
        if not (100 <= float(f.get("lon", 0)) <= 130 and -5 <= float(f.get("lat", 0)) <= 25):
            issue("warning", "features", fid, "坐标不在南海展示范围内")
        if f.get("type") not in VALID_TYPES:
            issue("warning", "features", fid, f"未知岛礁类型 {f.get('type')}")
        if f.get("controller") not in country_ids | {"NONE", "UNKNOWN"}:
            issue("error", "features", fid, f"未知控制方 {f.get('controller')}")
        for c in f.get("claimants", []):
            if c not in country_ids:
                issue("error", "features", fid, f"未知主张方 {c}")
        for sid in f.get("source_ids", []):
            if sid not in source_ids:
                issue("warning", "features", fid, f"未知来源 {sid}")
        if not (0 <= float(f.get("confidence", -1)) <= 1):
            issue("warning", "features", fid, "置信度不在 0–1")
        if f.get("data_status") == "osm_public" and (f.get("claimants") or f.get("controller") != "UNKNOWN"):
            issue("error", "features", fid, "OSM 补充记录不得包含主权/占有推断")

    # vessels and tracks
    for v in data.vessels:
        vid = v.get("id")
        if v.get("class_id") not in class_ids:
            issue("warning", "vessels", vid, f"未知舰级 {v.get('class_id')}")
        if v.get("category") not in VALID_CATEGORIES:
            issue("warning", "vessels", vid, f"未知类别 {v.get('category')}")
        if v.get("flag") not in country_ids | {"UNK", "MULTI"}:
            issue("warning", "vessels", vid, f"未知船旗 {v.get('flag')}")
        tr = data.tracks.get(vid, {})
        pts = tr.get("points", [])
        if len(pts) < 2:
            issue("error", "tracks", vid, "轨迹点不足")
        for p in pts:
            if not (-90 <= float(p.get("lat", 999)) <= 90 and -180 <= float(p.get("lon", 999)) <= 180):
                issue("error", "tracks", vid, "轨迹坐标越界")
                break
        if not tr.get("synthetic", True):
            issue("info", "tracks", vid, "轨迹标记为非合成，请确认外部授权与来源")

    # reference hulls
    for r in data.reference_vessels:
        if r.get("class_id") not in class_ids:
            issue("warning", "reference_vessels", r.get("id"), f"未知舰级 {r.get('class_id')}")
        if r.get("flag") not in country_ids:
            issue("warning", "reference_vessels", r.get("id"), f"未知国家 {r.get('flag')}")
        if not str(r.get("source_url", "")).startswith("http"):
            issue("warning", "reference_vessels", r.get("id"), "缺少公开来源 URL")

    # incidents
    for i in data.incidents:
        if i.get("feature_id") not in feature_ids:
            issue("error", "incidents", i.get("id"), "关联岛礁不存在")
        for vid in i.get("vessel_ids", []):
            if vid not in vessel_ids:
                issue("error", "incidents", i.get("id"), f"关联舰船不存在 {vid}")
        if not (0 <= float(i.get("assessment", {}).get("score", -1)) <= 100):
            issue("error", "incidents", i.get("id"), "威胁分数越界")

    # legal
    for r in data.legal_rules:
        if r.get("zone") not in VALID_ZONES:
            issue("warning", "legal_rules", r.get("id"), f"未知海域 {r.get('zone')}")
        if not r.get("legal_basis"):
            issue("warning", "legal_rules", r.get("id"), "缺少法律依据")
    for d in data.legal_documents:
        path = STATIC / str(d.get("path", "")).lstrip("/")
        if not path.is_file():
            issue("error", "legal_documents", d.get("id"), "本地文件缺失")
        else:
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != d.get("sha256"):
                issue("error", "legal_documents", d.get("id"), "本地文件 SHA-256 不匹配")

    # posts and sources
    for p in data.posts:
        if p.get("source_id") not in source_ids:
            issue("warning", "posts", p.get("id"), f"未知来源 {p.get('source_id')}")
        if not (-1 <= float(p.get("tone", 0)) <= 1):
            issue("warning", "posts", p.get("id"), "语调不在 -1 到 1")
        if not _parse(p.get("published_at")):
            issue("warning", "posts", p.get("id"), "发布时间不可解析")
    for s in data.sources:
        if not str(s.get("url", "")).startswith("http"):
            issue("warning", "sources", s.get("id"), "来源 URL 非 http(s)")
        if not (0 <= float(s.get("reliability", -1)) <= 1):
            issue("warning", "sources", s.get("id"), "可靠性不在 0–1")

    # weather / freshness
    wx_age = _age_hours(data.weather.get("generated_at"))
    if wx_age is None:
        issue("warning", "weather", "dataset", "缺少海况生成时间")
    elif wx_age > 12:
        issue("warning", "weather", "dataset", f"海况缓存已 {wx_age} 小时未更新")
    post_times = [t for t in (_age_hours(p.get("published_at")) for p in data.posts) if t is not None]
    live_posts = [p for p in data.posts if not p.get("synthetic")]
    if not live_posts:
        issue("info", "posts", "dataset", "当前新闻为合成示例；点击数据治理“抓取新闻”获取公开报道")
    if post_times and min(post_times) > 72:
        issue("warning", "posts", "dataset", "新闻缓存均超过 72 小时")

    errors = sum(1 for x in issues if x["severity"] == "error")
    warnings = sum(1 for x in issues if x["severity"] == "warning")
    return {
        "ok": errors == 0,
        "overall": "invalid" if errors else ("valid_with_warnings" if warnings else "valid"),
        "errors": errors, "warnings": warnings,
        "issues": issues[:200],
        "counts": {
            "features": len(data.features), "features_curated": sum(1 for f in data.features if f.get("data_status") != "osm_public"),
            "features_osm": sum(1 for f in data.features if f.get("data_status") == "osm_public"),
            "vessels": len(data.vessels), "reference_vessels": len(data.reference_vessels),
            "tracks": len(data.tracks), "incidents": len(data.incidents),
            "legal_rules": len(data.legal_rules), "legal_documents": len(data.legal_documents),
            "sources": len(data.sources), "posts": len(data.posts),
            "live_posts": len(live_posts), "synthetic_posts": len(data.posts) - len(live_posts),
        },
        "freshness": {
            "weather_generated_at": data.weather.get("generated_at"),
            "weather_age_hours": wx_age,
            "newest_post_age_hours": min(post_times) if post_times else None,
            "live_news": bool(live_posts),
        },
        "version": dataset_version(),
        "generated_at": now().isoformat(timespec="seconds"),
        "method": "本地 schema/坐标/引用/哈希/时效检查；不替代来源方核实。",
    }


def load_status(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
