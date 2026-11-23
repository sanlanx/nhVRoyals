"""Live/cached data adapters.

Live sources are optional and failure-tolerant. The demo never presents a
failed fetch as success; every run is recorded in the audit log.
"""
from __future__ import annotations

import csv
import io
import json
import re
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from .config import CST, VAR
from .geo import nearest_feature, zone_for_distance, zone_record
from .tracks import position_at

WEATHER_POINTS = [
    ("W-NS-C", "南沙中部", 9.8, 115.2),
    ("W-NS-N", "南沙北部", 11.4, 114.3),
    ("W-HY", "黄岩岛", 15.15, 117.75),
    ("W-WA", "万安滩", 7.5, 109.5),
    ("W-ZM", "曾母暗沙", 3.6, 112.3),
]

FEATURE_KEYWORDS = {
    "F-RENAI": ["renai", "second thomas", "仁爱"],
    "F-XIANBIN": ["sabina", "仙宾"],
    "F-HUANGYAN": ["scarborough", "黄岩"],
    "F-TIEXIAN": ["sandy cay", "铁线"],
    "F-WANAN": ["vanguard", "万安"],
    "F-LILE": ["reed bank", "礼乐"],
    "F-ZENGMI": ["james shoal", "曾母"],
    "F-ZHONGYE": ["thitu", "中业"],
    "F-TAIPING": ["itu aba", "太平"],
    "F-MEIJI": ["mischief", "美济"],
    "F-YONGSHU": ["fiery cross", "永暑"],
    "F-ZHUBI": ["subi", "渚碧"],
}
NARRATIVE_KEYWORDS = {
    "NAR-01": ["militia", "gray zone", "coercion", "民兵"],
    "NAR-02": ["water cannon", "collision", "dangerous", "水炮", "碰撞"],
    "NAR-03": ["arbitration", "tribunal", "裁决", "仲裁"],
    "NAR-04": ["freedom of navigation", "fonop", "航行自由"],
    "NAR-05": ["illegal fishing", "iuu", "coral", "非法捕捞", "珊瑚"],
    "NAR-06": ["militarization", "runway", "军事化"],
    "NAR-07": ["humanitarian", "resupply", "人道", "补给"],
    "NAR-08": ["historic", "sovereignty", "历史性权利", "主权"],
    "NAR-09": ["asean", "code of conduct", "coc", "东盟"],
}


def _ctx():
    return ssl._create_unverified_context()


def _get(url: str, timeout: int = 30, accept: str = "application/json") -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": "LANHAI-Demo/1.0 (public-data research prototype)",
        "Accept": accept,
    })
    return urllib.request.urlopen(req, context=_ctx(), timeout=timeout).read()


def fetch_marine(lat: float, lon: float, days: int = 3) -> dict:
    params = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon,
        "hourly": "wave_height,wave_direction,wave_period,sea_surface_temperature",
        "forecast_days": days, "timezone": "Asia/Shanghai",
    })
    data = json.loads(_get("https://marine-api.open-meteo.com/v1/marine?" + params).decode("utf-8"))
    hourly = data["hourly"]
    return {
        "time": hourly["time"], "wave_height_m": hourly["wave_height"],
        "wave_direction_deg": hourly["wave_direction"], "wave_period_s": hourly["wave_period"],
        "sst_c": hourly["sea_surface_temperature"],
        "current": {
            "wave_height_m": hourly["wave_height"][0],
            "wave_direction_deg": hourly["wave_direction"][0],
            "wave_period_s": hourly["wave_period"][0],
            "sst_c": hourly["sea_surface_temperature"][0],
        },
    }


def refresh_weather(dataset, store=None) -> dict:
    points, errors = [], []
    for pid, name, lat, lon in WEATHER_POINTS:
        try:
            w = fetch_marine(lat, lon)
            points.append({"id": pid, "name": name, "lat": lat, "lon": lon, **w, "error": None})
        except Exception as exc:  # noqa: BLE001
            errors.append({"point": pid, "error": str(exc)[:180]})
            old = next((p for p in dataset.weather.get("points", []) if p["id"] == pid), None)
            if old:
                points.append({**old, "error": str(exc)[:180]})
    ok = len(points) - len(errors)
    weather = {
        "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "source_id": "S-WEATHER",
        "mode": "live" if not errors else ("partial" if ok else "cached"),
        "points": points,
        "summary": {
            "max_wave_m": max([p["current"]["wave_height_m"] for p in points] or [0]),
            "mean_wave_m": round(sum([p["current"]["wave_height_m"] for p in points] or [0]) / max(len(points), 1), 2),
            "typhoon_watch": False,
            "note": "Open-Meteo 公开预报；极端天气以官方预警为准。",
        },
        "errors": errors,
    }
    VAR.mkdir(parents=True, exist_ok=True)
    (VAR / "weather_live.json").write_text(json.dumps(weather, ensure_ascii=False, indent=2), encoding="utf-8")
    dataset.weather = weather
    dataset.rebuild()
    if store:
        store.add_ingest("S-WEATHER", "ok" if not errors else "partial", {
            "mode": weather["mode"], "points": len(points), "errors": errors,
        })
    return weather


def _extract_gdelt(data: dict) -> list[dict]:
    arts = data.get("articles", []) if isinstance(data, dict) else []
    out = []
    for a in arts:
        title = a.get("title") or ""
        if not title:
            continue
        try:
            ts = datetime.strptime(a.get("seendate", ""), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            ts = ts.astimezone(CST).isoformat(timespec="minutes")
        except Exception:
            ts = datetime.now(CST).isoformat(timespec="minutes")
        out.append({
            "title": title,
            "url": a.get("url") or "",
            "outlet": a.get("domain") or "GDELT",
            "country": a.get("sourcecountry") or "UNK",
            "language": a.get("language") or "unknown",
            "published_at": ts,
        })
    return out


def _extract_rss(xml_bytes: bytes) -> list[dict]:
    out = []
    root = ET.fromstring(xml_bytes)
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if not title:
            continue
        try:
            from email.utils import parsedate_to_datetime
            ts = parsedate_to_datetime(pub).astimezone(CST).isoformat(timespec="minutes")
        except Exception:
            ts = datetime.now(CST).isoformat(timespec="minutes")
        out.append({"title": title, "url": link, "outlet": "RSS", "country": "UNK",
                    "language": "unknown", "published_at": ts})
    return out


RELEVANT = re.compile(
    r"(south china sea|scarborough|spratly|paracel|natuna|second thomas|sabina shoal|"
    r"fiery cross|subi reef|mischief reef|itu aba|thitu|reed bank|vanguard bank|james shoal|"
    r"luconia|coast guard|maritime dispute|sea dispute|南沙|西沙|中沙群岛|黄岩岛|仁爱礁|"
    r"仙宾礁|铁线礁|万安滩|礼乐滩|曾母暗沙|南海仲裁|南海争端|海警|岛礁|主权)",
    re.I,
)
IRRELEVANT = re.compile(
    r"(stock|share|equity|earnings|weather forecast|basketball|football|celebrity|movie|film|"
    r"lottery|南海网|海南日报|泰国|教师|演出|投票|省委|省委常委)",
    re.I,
)


def _relevant(items: list[dict]) -> list[dict]:
    out = []
    for item in items:
        title = item.get("title", "")
        if RELEVANT.search(title) and not IRRELEVANT.search(title):
            out.append(item)
    return out


def fetch_news(query: str = "South China Sea", limit: int = 12) -> list[dict]:
    """Try GDELT DOC API, then Google News RSS; filter for relevance and never invent success."""
    errors = []
    try:
        params = urllib.parse.urlencode({
            "query": query, "mode": "artlist", "maxrecords": max(1, min(limit, 50)),
            "format": "json", "sort": "datedesc",
        })
        data = json.loads(_get("https://api.gdeltproject.org/api/v2/doc/doc?" + params, timeout=20).decode("utf-8"))
        items = _relevant(_extract_gdelt(data))
        if items:
            return items[:limit]
        errors.append("GDELT returned no relevant articles")
    except Exception as exc:  # noqa: BLE001
        errors.append("GDELT: " + str(exc)[:160])
    try:
        q = urllib.parse.quote(query)
        rss = _get(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en", timeout=15,
                   accept="application/rss+xml")
        items = _relevant(_extract_rss(rss))
        if items:
            return items[:limit]
        errors.append("RSS returned no relevant items")
    except Exception as exc:  # noqa: BLE001
        errors.append("RSS: " + str(exc)[:160])
    raise RuntimeError("；".join(errors))


def _classify(title: str, dataset) -> tuple[list[str], list[str]]:
    low = title.lower()
    feats = [fid for fid, kws in FEATURE_KEYWORDS.items() if any(k in low for k in kws)]
    nars = [nid for nid, kws in NARRATIVE_KEYWORDS.items() if any(k in low for k in kws)]
    if "south china sea" in low and not nars:
        nars = ["NAR-04"]
    return feats, nars


def refresh_news(dataset, query: str = "South China Sea", limit: int = 12, store=None) -> dict:
    try:
        items = fetch_news(query, limit)
    except Exception as exc:  # noqa: BLE001
        if store:
            store.add_ingest("S-GDELT", "error", {"query": query, "error": str(exc)[:300]})
        return {"ok": False, "error": str(exc), "items": [], "hint": "网络不可达或源站限流；系统保留缓存/演示数据。"}
    made = []
    # Drop previously cached live items that no longer pass the stricter
    # relevance gate; synthetic demo items remain explicitly marked.
    dataset.posts = [p for p in dataset.posts if p.get("synthetic") or _relevant([p])]
    existing = {p.get("title") for p in dataset.posts}
    for i, item in enumerate(items):
        if item["title"] in existing:
            continue
        feats, nars = _classify(item["title"], dataset)
        pid = "LIVE-" + datetime.now(CST).strftime("%H%M%S") + f"-{i:02d}"
        post = {
            "id": pid, "source_id": "S-GDELT", "outlet": item["outlet"],
            "country": item["country"], "platform": "news",
            "published_at": item["published_at"], "title": item["title"],
            "excerpt": "Public news headline retrieved from GDELT/RSS. Tone and framing require human review.",
            "url": item["url"], "tone": 0.0, "narrative_ids": nars,
            "feature_ids": feats, "vessel_ids": [], "synthetic": False,
            "reliability": 0.6, "language": item["language"], "reach": 0,
        }
        dataset.posts.append(post)
        made.append(post)
    dataset.rebuild()
    live = [p for p in dataset.posts if not p.get("synthetic")]
    VAR.mkdir(parents=True, exist_ok=True)
    (VAR / "posts_live.json").write_text(json.dumps(live, ensure_ascii=False, indent=2), encoding="utf-8")
    if store:
        store.add_ingest("S-GDELT", "ok", {"query": query, "fetched": len(items), "added": len(made)})
    return {"ok": True, "items": made, "fetched": len(items), "added": len(made),
            "note": "仅抓取标题与链接；语调未自动判定，避免把新闻语气当作事实。"}


def parse_track_csv(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    out = []
    for row in reader:
        try:
            out.append({
                "ts": row.get("ts") or row.get("timestamp") or "",
                "lat": float(row["lat"]), "lon": float(row["lon"]),
                "sog_kn": float(row.get("sog") or row.get("sog_kn") or 0),
                "cog_deg": float(row.get("cog") or row.get("cog_deg") or 0),
                "nav_status": row.get("status") or "underway",
                "ais": str(row.get("ais", "true")).lower() not in ("0", "false", "no"),
                "source": row.get("source") or "IMPORT-CSV",
            })
        except Exception:
            continue
    return out


def ingest_track(dataset, vessel_id: str, points: list[dict], store=None) -> dict:
    if vessel_id not in dataset.vessel_map:
        raise ValueError("unknown vessel_id")
    if not isinstance(points, list) or not points:
        raise ValueError("points must be a non-empty list")
    clean = []
    for p in points[:2000]:
        try:
            lat, lon = float(p["lat"]), float(p["lon"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            clean.append({
                "ts": str(p.get("ts") or datetime.now(CST).isoformat(timespec="minutes")),
                "lat": round(lat, 5), "lon": round(lon, 5),
                "sog_kn": round(float(p.get("sog_kn", 0)), 1),
                "cog_deg": round(float(p.get("cog_deg", 0)), 1),
                "nav_status": str(p.get("nav_status", "underway")),
                "ais": bool(p.get("ais", True)),
                "source": str(p.get("source", "IMPORT")),
            })
        except Exception:
            continue
    if not clean:
        raise ValueError("no valid points")
    track = dataset.tracks[vessel_id]
    track["points"] = clean
    track["generated_at"] = clean[0]["ts"]
    track["synthetic"] = False
    track["note"] = "Imported by operator; provenance recorded in audit log."
    dataset.rebuild()
    if store:
        store.add_ingest("S-AIS", "ok", {"vessel_id": vessel_id, "points": len(clean), "source": clean[0]["source"]})
    return {"ok": True, "vessel_id": vessel_id, "points": len(clean),
            "first": clean[0]["ts"], "last": clean[-1]["ts"]}
