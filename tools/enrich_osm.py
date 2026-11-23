"""Supplement the curated gazetteer with named OSM reefs/islands.

OSM is used only as a geographic/public-name source. Sovereignty, occupation,
legal entitlement and facilities are deliberately left unknown; the curated
LANHAI records remain the authoritative analytic layer.

Run from the workspace root:
    python tools/enrich_osm.py
"""
from __future__ import annotations

import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "lanhai" / "data"
RAW = DATA / "osm_raw.json"
BBOX = (108.0, 3.0, 118.6, 17.8)
MAX_ADD = 80


def haversine(a, b):
    r = 3440.065
    lat1, lon1, lat2, lon2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(min(1, math.sqrt(h)))


def fetch():
    query = (
        '[out:json][timeout:90];'
        '(node["natural"="reef"](3,108,18,119);'
        'way["natural"="reef"](3,108,18,119);'
        'node["place"="island"](3,108,18,119);'
        'way["place"="island"](3,108,18,119););out center tags;'
    )
    body = urllib.parse.urlencode({"data": query}).encode()
    req = urllib.request.Request(
        "https://overpass-api.de/api/interpreter", data=body,
        headers={"User-Agent": "LANHAI-Demo/1.0 (public geographic research)"},
    )
    ctx = __import__("ssl")._create_unverified_context()
    raw = urllib.request.urlopen(req, context=ctx, timeout=120).read()
    RAW.write_bytes(raw)
    return json.loads(raw)


def main():
    data = json.loads(RAW.read_text(encoding="utf-8")) if RAW.exists() else fetch()
    curated = json.loads((DATA / "features.json").read_text(encoding="utf-8"))
    existing = [(float(f["lat"]), float(f["lon"])) for f in curated]
    names = {f.get("name_zh") for f in curated} | {f.get("name_en") for f in curated}

    candidates = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        if not (tags.get("natural") == "reef" or tags.get("seamark:type") == "reef" or tags.get("place") == "island"):
            continue
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        if lat is None or lon is None:
            continue
        lat, lon = float(lat), float(lon)
        if not (BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]):
            continue
        name_zh = (tags.get("name:zh") or "").strip()
        name_en = (tags.get("name:en") or "").strip()
        name = (name_zh or name_en or tags.get("name") or "").strip()
        if not name:
            continue
        if name in names:
            continue
        # Keep named reefs; islands are accepted only when they have an English
        # or Chinese name and are far from the curated list (avoids coastal noise).
        is_reef = tags.get("natural") == "reef" or tags.get("seamark:type") == "reef"
        if not is_reef and not (name_en or name_zh):
            continue
        if min((haversine((lat, lon), p) for p in existing), default=999) < 2.5:
            continue
        candidates.append({
            "osm_id": el.get("id"), "osm_type": el.get("type"),
            "name": name, "name_zh": name_zh or name, "name_en": name_en or name,
            "lat": round(lat, 5), "lon": round(lon, 5),
            "is_reef": is_reef, "tags": tags,
        })

    # De-duplicate by name/proximity, preferring reefs over generic islands.
    picked = []
    for c in sorted(candidates, key=lambda x: (not x["is_reef"], x["name"])):
        if any(haversine((c["lat"], c["lon"]), (p["lat"], p["lon"])) < 2.0 or c["name"].lower() == p["name"].lower() for p in picked):
            continue
        picked.append(c)
        if len(picked) >= MAX_ADD:
            break

    out = []
    for i, c in enumerate(picked, 1):
        out.append({
            "id": f"F-OSM-{i:03d}",
            "name_zh": c["name_zh"], "name_en": c["name_en"],
            "type": "reef" if c["is_reef"] else "island",
            "lat": c["lat"], "lon": c["lon"],
            "claimants": [], "controller": "UNKNOWN", "control_since": "—",
            "entitlement": "unknown",
            "entitlement_label": "公开地名（法律属性待核）",
            "entitlement_basis": "OSM 仅提供地理名称与坐标；本系统不据此推断主权、占有或海洋权利。",
            "facilities": "OSM 未标注",
            "note": "OpenStreetMap 公共地名补充记录；未标注主权、实际控制或设施。",
            "strategic_value": "低", "confidence": 0.55,
            "source_ids": ["S-OSM"], "disputed": False, "synthetic": False,
            "data_status": "osm_public", "osm_id": c["osm_id"], "osm_type": c["osm_type"],
            "source_url": f"https://www.openstreetmap.org/{c['osm_type']}/{c['osm_id']}",
            "tags": {k: v for k, v in c["tags"].items() if k in ("name", "name:zh", "name:en", "natural", "seamark:type", "place")},
        })
    (DATA / "features_osm.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    sources = json.loads((DATA / "sources.json").read_text(encoding="utf-8"))
    if not any(s["id"] == "S-OSM" for s in sources):
        sources.append({
            "id": "S-OSM", "name": "OpenStreetMap 公共地名", "org": "OpenStreetMap contributors",
            "type": "geospatial", "url": "https://www.openstreetmap.org/",
            "license": "ODbL 1.0", "status": "bundled", "refresh": "manual",
            "coverage": "南海区域公开岛礁/礁体名称与坐标（约80条补充记录）", "reliability": 0.6,
            "notes": "仅作为公开地名与坐标补充；不据此推断主权、占有、设施或法律属性。",
        })
        (DATA / "sources.json").write_text(json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"curated={len(curated)} osm_added={len(out)} total={len(curated)+len(out)} sources={len(sources)}")


if __name__ == "__main__":
    main()
