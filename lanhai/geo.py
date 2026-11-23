"""Geodesy, maritime-zone classification and analytic grid helpers.

All distances are nautical miles. Zone classification is an analytic aid:
it applies entitlement categories from UNCLOS Art. 121/13/60 in a simplified
way and must be reviewed against the applicable baselines and the positions of
the parties. It does not adjudicate sovereignty or maritime boundaries.
"""
from __future__ import annotations

import math
from typing import Iterable

EARTH_R_NM = 3440.065
NM_PER_DEG_LAT = 60.0

ZONE_META = {
    "territorial": {
        "label": "领海（0–12海里）", "short": "领海", "color": "#35d6c8",
        "note": "沿海国主权及于领海；外国船舶享有无害通过权。执法须符合UNCLOS第17–27条。",
    },
    "contiguous": {
        "label": "毗连区（12–24海里）", "short": "毗连区", "color": "#e7b45b",
        "note": "用于防止和惩治海关、财政、移民、卫生等特定违法行为（UNCLOS第33条）。",
    },
    "eez": {
        "label": "专属经济区（24–200海里）", "short": "专属经济区", "color": "#5ba7e8",
        "note": "沿海国对自然资源、经济开发、海洋科研与环境保护享有主权权利和管辖权；应顾及其他国家的航行自由。",
    },
    "disputed": {
        "label": "争议性邻近海域（0–24海里）", "short": "争议邻近", "color": "#e57b62",
        "note": "低潮高地、人工设施或主权主张重叠区域不当然产生领海；强制措施须经法律与政策审查，优先监视、取证与外交降级。",
    },
    "eez_claim": {
        "label": "主张性专属经济区（24–200海里）", "short": "主张性EEZ", "color": "#6d9dc7",
        "note": "专属经济区主张可能来自大陆海岸或群岛基线；在划界未决区域，执法须避免单方面升级。",
    },
    "high_seas": {
        "label": "公海（>200海里）", "short": "公海", "color": "#7f93a8",
        "note": "公海自由与船旗国专属管辖；沿海国仅可依UNCLOS第110条等有限情形行使登临权。",
    },
}


def haversine_nm(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_R_NM * math.asin(min(1.0, math.sqrt(h)))


def bearing_deg(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    dlon = math.radians(b[1] - a[1])
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def destination(lat: float, lon: float, bearing: float, distance_nm: float) -> tuple[float, float]:
    ang = distance_nm / EARTH_R_NM
    brg = math.radians(bearing)
    lat1, lon1 = math.radians(lat), math.radians(lon)
    lat2 = math.asin(math.sin(lat1) * math.cos(ang) + math.cos(lat1) * math.sin(ang) * math.cos(brg))
    lon2 = lon1 + math.atan2(
        math.sin(brg) * math.sin(ang) * math.cos(lat1),
        math.cos(ang) - math.sin(lat1) * math.sin(lat2),
    )
    return math.degrees(lat2), ((math.degrees(lon2) + 540.0) % 360.0) - 180.0


def interpolate(a: tuple[float, float], b: tuple[float, float], t: float) -> tuple[float, float]:
    """Great-circle interpolation (slerp)."""
    t = max(0.0, min(1.0, t))
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    v1 = (math.cos(lat1) * math.cos(lon1), math.cos(lat1) * math.sin(lon1), math.sin(lat1))
    v2 = (math.cos(lat2) * math.cos(lon2), math.cos(lat2) * math.sin(lon2), math.sin(lat2))
    dot = max(-1.0, min(1.0, sum(x * y for x, y in zip(v1, v2))))
    omega = math.acos(dot)
    if omega < 1e-8:
        return a
    so = math.sin(omega)
    k1, k2 = math.sin((1 - t) * omega) / so, math.sin(t * omega) / so
    x, y, z = (k1 * v1[i] + k2 * v2[i] for i in range(3))
    return math.degrees(math.asin(max(-1.0, min(1.0, z)))), math.degrees(math.atan2(y, x))


def circle_polygon(lat: float, lon: float, radius_nm: float, segments: int = 96) -> list[list[float]]:
    pts = []
    for i in range(segments + 1):
        brg = 360.0 * i / segments
        la, lo = destination(lat, lon, brg, radius_nm)
        pts.append([round(lo, 5), round(la, 5)])
    return pts


def point_in_polygon(lon: float, lat: float, ring: Iterable[Iterable[float]]) -> bool:
    pts = list(ring)
    inside = False
    if len(pts) < 3:
        return False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i][0], pts[i][1]
        xj, yj = pts[j][0], pts[j][1]
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def polygon_centroid(ring: list[list[float]]) -> tuple[float, float]:
    if not ring:
        return 0.0, 0.0
    s = 0.0
    cx = cy = 0.0
    for i in range(len(ring) - 1):
        x0, y0 = ring[i]
        x1, y1 = ring[i + 1]
        cross = x0 * y1 - x1 * y0
        s += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(s) < 1e-12:
        return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
    return cx / (3 * s), cy / (3 * s)


def feature_entitlement(feature: dict) -> str:
    return str(feature.get("entitlement", "low_tide"))


def zone_for_distance(feature: dict, distance_nm: float) -> str:
    ent = feature_entitlement(feature)
    if distance_nm <= 12:
        if ent in ("island_full", "rock_12_24"):
            return "territorial"
        if ent in ("low_tide", "artificial", "submerged"):
            return "disputed"
    if distance_nm <= 24:
        if ent in ("island_full", "rock_12_24"):
            return "contiguous"
        if ent in ("low_tide", "artificial", "submerged"):
            return "disputed"
    if distance_nm <= 200:
        if ent == "island_full":
            return "eez"
        if ent == "rock_12_24":
            return "high_seas"
        return "eez_claim"
    return "high_seas"


def zone_record(zone: str, feature: dict | None, distance_nm: float | None) -> dict:
    meta = ZONE_META.get(zone, ZONE_META["high_seas"])
    claim_based = zone in ("disputed", "eez_claim")
    return {
        "key": zone, "label": meta["label"], "short": meta["short"], "color": meta["color"],
        "note": meta["note"], "claim_based": claim_based,
        "feature_id": feature.get("id") if feature else None,
        "feature_name": feature.get("name_zh") if feature else None,
        "distance_nm": round(distance_nm, 1) if distance_nm is not None else None,
        "entitlement": feature.get("entitlement") if feature else None,
        "entitlement_label": feature.get("entitlement_label") if feature else None,
    }


def feature_rings(feature: dict) -> list[dict]:
    ent = feature_entitlement(feature)
    lat, lon = float(feature["lat"]), float(feature["lon"])
    rings = []
    if ent == "unknown":
        # OSM-only records are geographic names, not an assertion of entitlement.
        return []
    if ent == "island_full":
        specs = [(12, "territorial"), (24, "contiguous"), (200, "eez")]
    elif ent == "rock_12_24":
        specs = [(12, "territorial"), (24, "contiguous")]
    elif ent in ("low_tide", "artificial"):
        specs = [(12, "disputed"), (24, "disputed"), (200, "eez_claim")]
    else:
        specs = [(200, "eez_claim")]
    for radius, zone in specs:
        meta = ZONE_META[zone]
        rings.append({
            "radius_nm": radius, "zone": zone, "label": f"{radius}海里",
            "color": meta["color"], "claim_based": zone in ("disputed", "eez_claim"),
            "note": meta["note"],
            "geometry": circle_polygon(lat, lon, radius, 128 if radius < 30 else 192),
        })
    return rings


def nearest_feature(lat: float, lon: float, features: list[dict]) -> tuple[dict | None, float | None]:
    best, best_d = None, None
    for f in features:
        d = haversine_nm((lat, lon), (float(f["lat"]), float(f["lon"])))
        if best_d is None or d < best_d:
            best, best_d = f, d
    return best, best_d


def sea_area_for_point(lat: float, lon: float, areas: list[dict]) -> dict | None:
    for area in areas:
        if point_in_polygon(lon, lat, area.get("polygon", [])):
            return area
    return None


def grid_cells(bbox: tuple[float, float, float, float] = (105.0, 3.0, 120.0, 21.0), step: float = 2.0) -> list[dict]:
    lon0, lat0, lon1, lat1 = bbox
    cells = []
    row = 0
    lat = lat0
    while lat < lat1 - 1e-9:
        col = 0
        lon = lon0
        while lon < lon1 - 1e-9:
            code = f"SCS-{chr(65 + row)}{col + 1:02d}"
            cells.append({
                "id": code, "row": row, "col": col,
                "bbox": [lon, lat, min(lon + step, lon1), min(lat + step, lat1)],
                "center": [lat + step / 2, lon + step / 2],
            })
            lon += step
            col += 1
        lat += step
        row += 1
    return cells


def fmt_lat(lat: float) -> str:
    return f"{abs(lat):.3f}°{'N' if lat >= 0 else 'S'}"


def fmt_lon(lon: float) -> str:
    return f"{abs(lon):.3f}°{'E' if lon >= 0 else 'W'}"
