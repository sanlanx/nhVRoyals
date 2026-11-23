"""Preprocess public Natural Earth layers into compact, offline WebGIS assets.

Inputs are the unmodified Natural Earth GeoJSON files downloaded into
``lanhai/static/geo``. Outputs are deliberately small: the 3D globe uses a
global 50m land layer, while the regional chart uses a clipped 10m coastline.

Natural Earth is public domain (https://www.naturalearthdata.com/about/terms-of-use/).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "lanhai" / "static" / "geo"
BBOX = (103.0, -3.0, 128.0, 26.0)


def rings_of(geom: dict) -> list[list[list[float]]]:
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    if geom["type"] == "MultiPolygon":
        return [poly[0] for poly in geom["coordinates"]]
    return []


def clip_ring(ring: list[list[float]], box: tuple[float, float, float, float]) -> list[list[float]]:
    """Sutherland-Hodgman clip against an axis-aligned lon/lat box."""
    xmin, ymin, xmax, ymax = box
    edges = (
        (lambda p: p[0] >= xmin, lambda a, b: intersect_x(a, b, xmin)),
        (lambda p: p[0] <= xmax, lambda a, b: intersect_x(a, b, xmax)),
        (lambda p: p[1] >= ymin, lambda a, b: intersect_y(a, b, ymin)),
        (lambda p: p[1] <= ymax, lambda a, b: intersect_y(a, b, ymax)),
    )
    out = ring
    for inside, cut in edges:
        if not out:
            return []
        src, out = out, []
        prev = src[-1]
        prev_in = inside(prev)
        for cur in src:
            cur_in = inside(cur)
            if cur_in:
                if not prev_in:
                    out.append(cut(prev, cur))
                out.append(cur)
            elif prev_in:
                out.append(cut(prev, cur))
            prev, prev_in = cur, cur_in
    return out


def intersect_x(a, b, x):
    t = (x - a[0]) / (b[0] - a[0]) if b[0] != a[0] else 0
    return [x, a[1] + t * (b[1] - a[1])]


def intersect_y(a, b, y):
    t = (y - a[1]) / (b[1] - a[1]) if b[1] != a[1] else 0
    return [a[0] + t * (b[0] - a[0]), y]


def rdp(points: list[list[float]], eps: float) -> list[list[float]]:
    """Ramer-Douglas-Peucker simplification for a closed ring."""
    if len(points) <= 4:
        return points
    start, end = points[0], points[-1]
    dmax, idx = 0.0, 0
    for i in range(1, len(points) - 1):
        d = point_line_dist(points[i], start, end)
        if d > dmax:
            dmax, idx = d, i
    if dmax > eps:
        a = rdp(points[: idx + 1], eps)
        b = rdp(points[idx:], eps)
        return a[:-1] + b
    return [start, end]


def point_line_dist(p, a, b):
    if a == b:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (
        (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
    )
    t = max(0, min(1, t))
    q = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]
    return math.hypot(p[0] - q[0], p[1] - q[1])


def ring_area(ring: list[list[float]]) -> float:
    if len(ring) < 3:
        return 0
    s = 0.0
    for i in range(len(ring) - 1):
        s += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
    return abs(s) / 2


def round_ring(ring, nd=3):
    out = [[round(p[0], nd), round(p[1], nd)] for p in ring]
    if out and out[0] != out[-1]:
        out.append(out[0][:])
    # drop consecutive duplicates
    clean = [out[0]]
    for p in out[1:]:
        if p != clean[-1]:
            clean.append(p)
    return clean if len(clean) >= 4 else []


def build_land(src: Path, eps: float, min_area: float, clip: bool):
    data = json.loads(src.read_text(encoding="utf-8"))
    out = []
    for feat in data["features"]:
        for ring in rings_of(feat["geometry"]):
            if clip:
                ring = clip_ring(ring, BBOX)
            if len(ring) < 3:
                continue
            if ring_area(ring) < min_area and not clip:
                continue
            simple = rdp(ring, eps)
            clean = round_ring(simple)
            if clean:
                out.append(clean)
    out.sort(key=ring_area, reverse=True)
    return out


def build_countries(src: Path):
    data = json.loads(src.read_text(encoding="utf-8"))
    wanted = {
        "China", "Vietnam", "Philippines", "Malaysia", "Brunei", "Indonesia",
        "Taiwan", "Thailand", "Cambodia", "Laos", "Singapore", "Myanmar",
        "Japan", "Australia", "United States of America",
    }
    out = []
    for feat in data["features"]:
        props = feat["properties"]
        admin = props.get("ADMIN")
        if admin not in wanted:
            continue
        rings = []
        for ring in rings_of(feat["geometry"]):
            clipped = clip_ring(ring, BBOX)
            if len(clipped) < 3:
                continue
            clean = round_ring(rdp(clipped, 0.02), 3)
            if clean and ring_area(clean) > 0.002:
                rings.append(clean)
        if rings:
            out.append({
                "id": props.get("ISO_A3") or admin[:3].upper(),
                "name": admin,
                "name_zh": props.get("NAME_ZH") or admin,
                "rings": rings,
            })
    return out


def lines_of(geom: dict) -> list[list[list[float]]]:
    if geom["type"] == "LineString":
        return [geom["coordinates"]]
    if geom["type"] == "MultiLineString":
        return list(geom["coordinates"])
    return []


def _inside(p, box):
    return box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]


def clip_line(line, box):
    """Keep the segments of a line that fall inside the box (simple sampling)."""
    out = []
    current = []
    for p in line:
        if _inside(p, box):
            current.append(p)
        else:
            if len(current) >= 2:
                out.append(current)
            current = []
    if len(current) >= 2:
        out.append(current)
    return out


def build_reefs(src: Path):
    data = json.loads(src.read_text(encoding="utf-8"))
    lines = []
    for feat in data["features"]:
        for line in lines_of(feat["geometry"]):
            for clipped in clip_line(line, BBOX):
                if len(clipped) < 2:
                    continue
                clean = [[round(p[0], 4), round(p[1], 4)] for p in clipped]
                # keep a few consecutive duplicate points out
                dedup = [clean[0]]
                for p in clean[1:]:
                    if p != dedup[-1]:
                        dedup.append(p)
                if len(dedup) >= 2:
                    lines.append(dedup)
    return lines


def main():
    world = build_land(GEO / "ne_50m_land.geojson", 0.15, 0.03, False)
    region = build_land(GEO / "ne_10m_land.geojson", 0.012, 0.0, True)
    countries = build_countries(GEO / "ne_50m_admin_0_countries.geojson")
    reefs = build_reefs(GEO / "ne_10m_reefs.geojson")
    (GEO / "world.json").write_text(json.dumps({"land": world}, separators=(",", ":")), encoding="utf-8")
    (GEO / "region.json").write_text(
        json.dumps({"land": region, "countries": countries, "reefs": reefs}, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"world rings={len(world)} bytes={(GEO / 'world.json').stat().st_size}")
    print(f"region rings={len(region)} countries={len(countries)} reefs={len(reefs)} "
          f"bytes={(GEO / 'region.json').stat().st_size}")


if __name__ == "__main__":
    main()
