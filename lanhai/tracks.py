"""Deterministic synthetic track generation for the demonstration scenario."""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from .config import CST, SCENARIO_START, TRACK_POINTS, TRACK_STEP_MIN
from .geo import bearing_deg, destination, interpolate

AIS_DARK = {"V-UNK-01", "V-UNK-02"}
AIS_INTERMITTENT = {"V-PCG-01", "V-FV-02", "V-FV-01"}


def _position(spec: dict, t: float) -> tuple[float, float]:
    pattern = spec.get("pattern", "loiter")
    if pattern == "racetrack":
        center = tuple(spec["center"])
        u = (float(spec.get("phase", 0.0)) + t) % 1.0
        along = math.sin(2 * math.pi * u) * float(spec.get("length_nm", 20)) / 2
        cross = math.cos(2 * math.pi * u) * 1.5
        p = destination(center[0], center[1], float(spec.get("bearing", 0)), along)
        return destination(p[0], p[1], float(spec.get("bearing", 0)) + 90, cross)
    if pattern == "orbit":
        center = tuple(spec["center"])
        u = (float(spec.get("phase", 0.0)) + t) % 1.0
        radius = float(spec.get("radius_nm", 3.0)) * (0.92 + 0.08 * math.sin(2 * math.pi * u))
        return destination(center[0], center[1], 360.0 * u, radius)
    if pattern == "transit":
        a = tuple(spec["start"])
        b = tuple(spec["end"])
        u = (float(spec.get("phase", 0.0)) + t) % 2.0
        if u > 1.0:
            u = 2.0 - u
        return interpolate(a, b, u)
    center = tuple(spec.get("center", (10.0, 114.0)))
    u = (float(spec.get("phase", 0.0)) + t * 0.55) % 1.0
    radius = float(spec.get("radius_nm", 2.0)) * (0.55 + 0.45 * math.sin(2 * math.pi * u))
    return destination(center[0], center[1], 360.0 * u, radius)


def generate_tracks(vessels: list[dict]) -> dict[str, dict]:
    start = datetime.fromisoformat(SCENARIO_START)
    out: dict[str, dict] = {}
    for vessel in vessels:
        spec = vessel.get("track_spec") or {}
        points = []
        for i in range(TRACK_POINTS):
            t = i / (TRACK_POINTS - 1)
            lat, lon = _position(spec, t)
            lat2, lon2 = _position(spec, min(1.0, t + 0.01))
            cog = bearing_deg((lat, lon), (lat2, lon2))
            base_speed = float(spec.get("speed_kn", 10))
            if spec.get("pattern") == "transit":
                u = (float(spec.get("phase", 0.0)) + t) % 2.0
                if u > 0.94 or u < 0.06:
                    base_speed *= 0.55
            sog = max(0.2, base_speed + math.sin(i * 0.77 + len(vessel["id"])) * 1.1)
            if spec.get("pattern") == "loiter":
                sog = max(1.0, base_speed + math.sin(i * 0.9) * 1.8)
            ais = True
            if vessel["id"] in AIS_DARK:
                ais = False
            elif vessel["id"] in AIS_INTERMITTENT:
                ais = i % 11 not in (4, 5)
            status = "anchored" if sog < 1.5 else ("patrolling" if spec.get("pattern") in ("racetrack", "orbit") else "underway")
            ts = start + timedelta(minutes=i * TRACK_STEP_MIN)
            points.append({
                "ts": ts.isoformat(timespec="minutes"),
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "sog_kn": round(sog, 1),
                "cog_deg": round(cog, 1),
                "nav_status": status,
                "ais": ais,
                "source": "SIM-AIS" if ais else "SIM-RADAR/EO",
            })
        out[vessel["id"]] = {
            "vessel_id": vessel["id"],
            "generated_at": start.isoformat(timespec="minutes"),
            "step_min": TRACK_STEP_MIN,
            "points": points,
            "pattern": spec.get("pattern", "loiter"),
            "synthetic": True,
            "note": "Deterministic synthetic track for demonstration; not AIS data.",
        }
    return out


def position_at(track: dict, when: datetime) -> dict:
    """Return interpolated point at a time, clamped to track ends."""
    pts = track.get("points", [])
    if not pts:
        return {}
    try:
        first = datetime.fromisoformat(pts[0]["ts"])
        step = int(track.get("step_min", 30))
    except Exception:
        return pts[0]
    delta = (when - first).total_seconds() / 60.0
    if delta <= 0:
        return pts[0]
    if delta >= (len(pts) - 1) * step:
        return pts[-1]
    idx = int(delta // step)
    frac = (delta - idx * step) / step
    a, b = pts[idx], pts[min(idx + 1, len(pts) - 1)]
    lat = a["lat"] + (b["lat"] - a["lat"]) * frac
    lon = a["lon"] + (b["lon"] - a["lon"]) * frac
    return {
        **a,
        "lat": round(lat, 5), "lon": round(lon, 5),
        "sog_kn": round(a["sog_kn"] + (b["sog_kn"] - a["sog_kn"]) * frac, 1),
        "cog_deg": round(a["cog_deg"] + (b["cog_deg"] - a["cog_deg"]) * frac, 1),
    }


def summary(track: dict) -> dict:
    pts = track.get("points", [])
    if not pts:
        return {"points": 0}
    return {
        "points": len(pts),
        "from": pts[0]["ts"], "to": pts[-1]["ts"],
        "min_lat": min(p["lat"] for p in pts), "max_lat": max(p["lat"] for p in pts),
        "min_lon": min(p["lon"] for p in pts), "max_lon": max(p["lon"] for p in pts),
        "avg_sog": round(sum(p["sog_kn"] for p in pts) / len(pts), 1),
        "ais_gaps": sum(1 for p in pts if not p["ais"]),
    }
