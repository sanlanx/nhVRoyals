"""Dataset assembly, enrichment, graph analytics and bootstrap payload."""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from . import __product__, __tagline__, __version__
from .config import (
    DATA, DATA_BOUNDARY, DISCLAIMER, ROLES, SCENARIO_NOW, SCENARIO_START, VAR, scenario_dt,
)
from .geo import (
    feature_rings, grid_cells, haversine_nm, nearest_feature, sea_area_for_point,
    zone_for_distance, zone_record,
)
from .legal import catalog_for_ui, load_catalog, select
from .risk import assess
from .tracks import generate_tracks, position_at, summary as track_summary


def _load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class Dataset:
    def __init__(self) -> None:
        self.countries = _load("countries.json")
        self.features = _load("features.json")
        # Public OSM gazetteer supplement (geographic names only; no claim or
        # occupation inference). Kept separate so curated records remain auditable.
        osm_path = DATA / "features_osm.json"
        if osm_path.exists():
            self.features = self.features + json.loads(osm_path.read_text(encoding="utf-8"))
        self.sea_areas = _load("sea_areas.json")
        self.vessel_classes = _load("vessel_classes.json")
        self.vessels = _load("vessels.json")
        self.reference_vessels = _load("reference_vessels.json") if (DATA / "reference_vessels.json").exists() else []
        self.incidents = _load("incidents.json")
        self.legal_instruments = _load("legal_instruments.json")
        self.legal_documents = _load("legal_documents.json") if (DATA / "legal_documents.json").exists() else []
        self.legal_rules = _load("legal_rules.json")
        self.prohibited = _load("prohibited.json")
        self.narratives = _load("narratives.json")
        self.posts = _load("posts.json")
        live_posts_path = VAR / "posts_live.json"
        if live_posts_path.exists():
            try:
                live = json.loads(live_posts_path.read_text(encoding="utf-8"))
                seen_titles = {p.get("title") for p in self.posts}
                self.posts += [p for p in live if p.get("title") not in seen_titles]
            except Exception:
                pass
        self.sources = _load("sources.json")
        self.weather = _load("weather.json")
        live_weather_path = VAR / "weather_live.json"
        if live_weather_path.exists():
            try:
                self.weather = json.loads(live_weather_path.read_text(encoding="utf-8"))
            except Exception:
                pass

        self.country_map = {x["id"]: x for x in self.countries}
        self.feature_map = {x["id"]: x for x in self.features}
        self.area_map = {x["id"]: x for x in self.sea_areas}
        self.class_map = {x["id"]: x for x in self.vessel_classes}
        self.vessel_map = {x["id"]: x for x in self.vessels}
        self.incident_map = {x["id"]: x for x in self.incidents}
        self.source_map = {x["id"]: x for x in self.sources}
        self.narrative_map = {x["id"]: x for x in self.narratives}
        self.post_map = {x["id"]: x for x in self.posts}

        self.tracks = generate_tracks(self.vessels)
        self.grid = grid_cells()
        self.legal_catalog = catalog_for_ui(self.legal_rules, self.prohibited)
        self.assessments: dict[str, dict] = {}
        self.legal_packages: dict[str, dict] = {}
        self._enrich()
        self.graph = self._build_graph()
        self.correlation = self._build_correlation()
        self.stats = self._stats()
        self.updated_at = datetime.now().astimezone().isoformat(timespec="seconds")

    def rebuild(self) -> None:
        """Recompute derived state after an ingest without reloading seed files."""
        for f in self.features:
            f["incident_ids"] = []
            f["nearby_vessel_ids"] = []
        self.assessments = {}
        self.legal_packages = {}
        self._enrich()
        self.graph = self._build_graph()
        self.correlation = self._build_correlation()
        self.stats = self._stats()
        self.updated_at = datetime.now().astimezone().isoformat(timespec="seconds")

    # ------------------------------------------------------------------ enrich
    def _enrich(self) -> None:
        for f in self.features:
            controller = f.get("controller")
            if controller in (None, "NONE"):
                fallback = "无人驻守"
            elif controller == "UNKNOWN" or controller not in self.country_map:
                fallback = "未标注"
            else:
                fallback = self.country_map[controller]["name"]
            f["controller_name"] = self.country_map.get(controller, {}).get("name", fallback)
            f["controller_color"] = self.country_map.get(controller, {}).get("color", "#708090")
            f["claimant_names"] = [self.country_map.get(c, {}).get("name", c) for c in f.get("claimants", [])]
            f["rings"] = feature_rings(f)
            f["sea_area"] = None
            f["incident_ids"] = [i["id"] for i in self.incidents if i.get("feature_id") == f["id"]]
            f["nearby_vessel_ids"] = []
        for area in self.sea_areas:
            area["feature_count"] = len(area.get("feature_ids", []))
            area["incident_count"] = len([
                i for i in self.incidents
                if self.feature_map.get(i.get("feature_id"), {}).get("id") in area.get("feature_ids", [])
            ])
        for f in self.features:
            for area in self.sea_areas:
                if f["id"] in area.get("feature_ids", []):
                    f["sea_area"] = {"id": area["id"], "name": area["name"], "risk": area["risk"]}
                    break

        now = scenario_dt()
        for v in self.vessels:
            cls = self.class_map.get(v.get("class_id"), {})
            track = self.tracks.get(v["id"], {})
            pos = position_at(track, now) if track else {}
            nearest, dist = nearest_feature(pos.get("lat", 0), pos.get("lon", 0), self.features) if pos else (None, None)
            zone = zone_for_distance(nearest, dist) if nearest else "high_seas"
            v["class_ref"] = cls
            v["class_name"] = cls.get("name", "未知")
            v["position"] = pos
            v["nearest_feature"] = {"id": nearest["id"], "name": nearest["name_zh"]} if nearest else None
            v["nearest_distance_nm"] = round(dist, 1) if dist is not None else None
            v["zone"] = zone_record(zone, nearest, dist)
            v["track_summary"] = track_summary(track)
            v["country_name"] = self.country_map.get(v.get("flag", ""), {}).get("name", v.get("flag", ""))
            v["country_color"] = self.country_map.get(v.get("flag", ""), {}).get("color", "#8aa0b4")
            if nearest and dist is not None and dist <= 30:
                self.feature_map[nearest["id"]].setdefault("nearby_vessel_ids", []).append(v["id"])

        for rv in self.reference_vessels:
            rv["class_ref"] = self.class_map.get(rv.get("class_id"), {})
            rv["class_name"] = rv["class_ref"].get("name", rv.get("class_id", "—"))
            rv["country_name"] = self.country_map.get(rv.get("flag", ""), {}).get("name", rv.get("flag", ""))
            rv["country_color"] = self.country_map.get(rv.get("flag", ""), {}).get("color", "#8aa0b4")

        for inc in self.incidents:
            inc["feature"] = self.feature_map.get(inc.get("feature_id"))
            inc["vessels"] = [self.vessel_map[x] for x in inc.get("vessel_ids", []) if x in self.vessel_map]
            inc["primary_vessel"] = self.vessel_map.get(inc.get("primary_vessel_id"))
            a = assess(inc, self.features, self.vessel_map, self.tracks, self.weather, self.posts,
                       self.narratives, self.source_map, when=now)
            inc["assessment"] = a
            self.assessments[inc["id"]] = a
            lp = select(a, self.legal_rules, self.prohibited)
            self.legal_packages[inc["id"]] = lp
            inc["legal"] = lp
            inc["narrative_count"] = len(a["linked_posts"])
            inc["tone"] = a["avg_tone"]

    # ------------------------------------------------------------------- graph
    def _build_graph(self) -> dict:
        nodes: dict[str, dict] = {}
        edges: list[dict] = []

        def node(nid, label, kind, weight=1.0, **meta):
            if nid not in nodes:
                nodes[nid] = {"id": nid, "label": label, "type": kind, "weight": weight, **meta}
            return nid

        def edge(a, b, kind, weight=1.0):
            if a in nodes and b in nodes and a != b:
                edges.append({"source": a, "target": b, "type": kind, "weight": round(weight, 2)})

        for n in self.narratives:
            node("N:" + n["id"], n["title"], "narrative", 2.0 + n["volume"] / 20, narrative_id=n["id"])
        for p in self.posts:
            node("P:" + p["id"], p["title"], "post", 1.0 + abs(p["tone"]), post_id=p["id"], synthetic=p.get("synthetic", True))
            src = self.source_map.get(p["source_id"], {})
            node("S:" + p["source_id"], src.get("name", p["source_id"]), "source", 1.0,
                 source_id=p["source_id"], status=src.get("status", "unknown"))
            edge("P:" + p["id"], "S:" + p["source_id"], "published_by", 1.0)
            for nid in p.get("narrative_ids", []):
                edge("P:" + p["id"], "N:" + nid, "frames", 1.2)
            for fid in p.get("feature_ids", []):
                f = self.feature_map.get(fid, {})
                node("F:" + fid, f.get("name_zh", fid), "feature", 2.0,
                     feature_id=fid, controller=f.get("controller"))
                edge("P:" + p["id"], "F:" + fid, "mentions", 1.0)
            for vid in p.get("vessel_ids", []):
                vv = self.vessel_map.get(vid, {})
                node("V:" + vid, vv.get("name", vid), "vessel", 1.5, vessel_id=vid, flag=vv.get("flag"))
                edge("P:" + p["id"], "V:" + vid, "mentions", 1.0)
        for n in self.narratives:
            for c in n.get("countries", []):
                node("C:" + c, self.country_map.get(c, {}).get("name", c), "country", 2.0, country_id=c)
                edge("N:" + n["id"], "C:" + c, "resonates_in", 1.0)
        for f in self.features:
            if not f.get("incident_ids") and not f.get("disputed"):
                continue
            node("F:" + f["id"], f["name_zh"], "feature", 2.0 + (1.0 if f.get("strategic_value") == "高" else 0), feature_id=f["id"], controller=f.get("controller"))
            for c in f.get("claimants", []):
                node("C:" + c, self.country_map.get(c, {}).get("name", c), "country", 2.0, country_id=c)
                edge("F:" + f["id"], "C:" + c, "claimed_by", 1.0)
        for v in self.vessels:
            if not v["id"] in {x for i in self.incidents for x in i.get("vessel_ids", [])}:
                continue
            node("V:" + v["id"], v["name"], "vessel", 1.5, vessel_id=v["id"], flag=v.get("flag"))
            node("C:" + v.get("flag", "UNK"), self.country_map.get(v.get("flag", ""), {}).get("name", v.get("flag", "")), "country", 2.0, country_id=v.get("flag"))
            edge("V:" + v["id"], "C:" + v.get("flag", "UNK"), "flags", 1.0)
        for inc in self.incidents:
            node("I:" + inc["id"], inc["title"], "incident", 2.4, incident_id=inc["id"], severity=inc["assessment"]["tier"])
            edge("I:" + inc["id"], "F:" + inc["feature_id"], "located_at", 1.4)
            for vid in inc.get("vessel_ids", []):
                if "V:" + vid in nodes:
                    edge("I:" + inc["id"], "V:" + vid, "involves", 1.2)
            for p in inc["assessment"].get("linked_posts", []):
                if "P:" + p["id"] in nodes:
                    edge("I:" + inc["id"], "P:" + p["id"], "narrative_link", 1.0)
        for s in self.sources:
            if "S:" + s["id"] not in nodes:
                node("S:" + s["id"], s["name"], "source", 1.0, source_id=s["id"], status=s["status"])
        degree = Counter()
        wdegree = Counter()
        for e in edges:
            degree[e["source"]] += 1
            degree[e["target"]] += 1
            wdegree[e["source"]] += e["weight"]
            wdegree[e["target"]] += e["weight"]
        for nid, n in nodes.items():
            n["degree"] = degree[nid]
            n["weighted_degree"] = round(wdegree[nid], 1)
        # simple bridge-ish score: neighbours that are otherwise poorly connected
        neighbours = defaultdict(set)
        for e in edges:
            neighbours[e["source"]].add(e["target"])
            neighbours[e["target"]].add(e["source"])
        for nid, n in nodes.items():
            spread = 0.0
            for other in neighbours[nid]:
                spread += 1.0 / max(1, len(neighbours[other]))
            n["bridge_score"] = round(spread / max(1, len(neighbours[nid])), 2)
        return {
            "nodes": list(nodes.values()),
            "edges": edges,
            "metrics": {
                "nodes": len(nodes), "edges": len(edges),
                "density": round(2 * len(edges) / max(1, len(nodes) * (len(nodes) - 1)), 3),
                "top_connectors": sorted(nodes.values(), key=lambda x: x["weighted_degree"], reverse=True)[:8],
            },
        }

    def _build_correlation(self) -> dict:
        rows = []
        for inc in self.incidents:
            a = inc["assessment"]
            posts = a.get("linked_posts", [])
            nars = Counter(n for p in posts for n in p.get("narrative_ids", []))
            feats = Counter(f for p in posts for f in p.get("feature_ids", []))
            vessels = Counter(v for p in posts for v in p.get("vessel_ids", []))
            score = round(min(100, len(posts) * 11 + max(0, -a["avg_tone"]) * 32 + a["narrative_pressure"] * 0.35), 1)
            rows.append({
                "incident_id": inc["id"], "incident_title": inc["title"],
                "feature_id": inc.get("feature_id"), "feature_name": (inc.get("feature") or {}).get("name_zh"),
                "post_count": len(posts), "avg_tone": a["avg_tone"], "narrative_pressure": a["narrative_pressure"],
                "correlation": score,
                "narratives": [{"id": k, "title": self.narrative_map.get(k, {}).get("title", k), "count": v} for k, v in nars.most_common(4)],
                "vessels": [{"id": k, "name": self.vessel_map.get(k, {}).get("name", k), "count": v} for k, v in vessels.most_common(3)],
                "timeline": self._hourly_timeline(posts),
            })
        rows.sort(key=lambda x: x["correlation"], reverse=True)
        pairs = []
        for inc in self.incidents:
            for p in inc["assessment"].get("linked_posts", []):
                for nid in p.get("narrative_ids", []):
                    pairs.append((inc["feature_id"], nid, inc["id"], p["id"]))
        pair_counts = Counter((a, b) for a, b, _, _ in pairs)
        top_pairs = [{
            "feature_id": a, "feature_name": self.feature_map.get(a, {}).get("name_zh", a),
            "narrative_id": b, "narrative_title": self.narrative_map.get(b, {}).get("title", b),
            "count": c, "examples": [x[3] for x in pairs if x[0] == a and x[1] == b][:3],
        } for (a, b), c in pair_counts.most_common(8)]
        hourly = Counter()
        for p in self.posts:
            try:
                dt = datetime.fromisoformat(p["published_at"])
                hourly[dt.strftime("%H:00")] += 1
            except Exception:
                pass
        return {
            "rows": rows, "top_pairs": top_pairs,
            "hourly_posts": [{"hour": k, "count": v} for k, v in sorted(hourly.items())],
            "method": "事件—实体—叙事共现 + 语调 + 时间窗口的透明启发式关联；相关不等于因果。",
        }

    def _hourly_timeline(self, posts: list[dict]) -> list[dict]:
        buckets = Counter()
        for p in posts:
            try:
                buckets[datetime.fromisoformat(p["published_at"]).strftime("%H:00")] += 1
            except Exception:
                continue
        return [{"hour": k, "count": v} for k, v in sorted(buckets.items())]

    # ------------------------------------------------------------------- stats
    def _stats(self) -> dict:
        active = [v for v in self.vessels if v.get("status") in ("underway", "patrolling")]
        high = [i for i in self.incidents if i["assessment"]["tier_key"] in ("high", "severe")]
        tracks_points = sum(len(t.get("points", [])) for t in self.tracks.values())
        by_flag = Counter(v.get("flag") for v in self.vessels)
        by_zone = Counter(i["assessment"]["zone"]["key"] for i in self.incidents)
        controllers = Counter(f.get("controller") for f in self.features if f.get("controller") not in (None, "NONE"))
        types = Counter(f.get("type") for f in self.features)
        return {
            "vessels_total": len(self.vessels),
            "reference_vessels": len(self.reference_vessels),
            "vessels_active": len(active),
            "vessels_by_flag": [{"flag": k, "name": self.country_map.get(k, {}).get("name", k), "count": v} for k, v in by_flag.most_common()],
            "incidents_total": len(self.incidents),
            "incidents_active": sum(1 for i in self.incidents if i.get("status") == "active"),
            "high_risk": len(high),
            "features_total": len(self.features),
            "features_curated": sum(1 for f in self.features if f.get("data_status") != "osm_public"),
            "features_osm": sum(1 for f in self.features if f.get("data_status") == "osm_public"),
            "features_disputed": sum(1 for f in self.features if f.get("disputed")),
            "sea_areas": len(self.sea_areas),
            "grid_cells": len(self.grid),
            "sources": len(self.sources),
            "posts": len(self.posts),
            "narratives": len(self.narratives),
            "rules": len(self.legal_rules),
            "instruments": len(self.legal_instruments),
            "track_points": tracks_points,
            "controllers": [{"country": k, "name": self.country_map.get(k, {}).get("name", k), "count": v} for k, v in controllers.most_common()],
            "feature_types": [{"type": k, "count": v} for k, v in types.most_common()],
            "incidents_by_zone": [{"zone": k, "label": zone_record(k, None, None)["short"], "count": v} for k, v in by_zone.most_common()],
            "weather_mode": self.weather.get("mode"),
            "scenario_start": SCENARIO_START,
            "scenario_now": SCENARIO_NOW,
        }

    # ------------------------------------------------------------------- query
    def enrich_incident(self, inc: dict) -> dict:
        a = self.assessments[inc["id"]]
        lp = self.legal_packages[inc["id"]]
        return {
            **inc,
            "feature": inc.get("feature"),
            "vessels": inc.get("vessels", []),
            "assessment": a,
            "legal": lp,
            "recommended_actions": lp.get("recommended", []),
            "conditional_actions": lp.get("conditional", []),
        }

    def search(self, q: str) -> list[dict]:
        q = q.strip().lower()
        if not q:
            return []
        out = []
        for f in self.features:
            if q in (f["name_zh"] + f["name_en"] + f["id"]).lower():
                out.append({"type": "feature", "id": f["id"], "label": f["name_zh"], "sub": f["name_en"], "view": "map"})
        for v in self.vessels:
            if q in (v["name"] + v["name_en"] + v["id"] + v.get("operator", "")).lower():
                out.append({"type": "vessel", "id": v["id"], "label": v["name"], "sub": v.get("operator", ""), "view": "vessels"})
        for i in self.incidents:
            if q in (i["title"] + i.get("summary", "")).lower():
                out.append({"type": "incident", "id": i["id"], "label": i["title"], "sub": i["assessment"]["tier"], "view": "incidents"})
        for n in self.narratives:
            if q in (n["title"] + n.get("summary", "")).lower():
                out.append({"type": "narrative", "id": n["id"], "label": n["title"], "sub": n.get("frame", ""), "view": "cognitive"})
        for r in self.legal_rules:
            if q in (r["title"] + r.get("action", "") + r.get("conditions", "")).lower():
                out.append({"type": "rule", "id": r["id"], "label": r["title"], "sub": r["zone"], "view": "legal"})
        return out[:20]

    # --------------------------------------------------------------- bootstrap
    def bootstrap(self) -> dict:
        return {
            "meta": {
                "product": __product__, "tagline": __tagline__, "version": __version__,
                "scenario": "2026-11 南海多域执法演练（合成）",
                "classification": "PUBLIC DATA · SYNTHETIC SCENARIO · DECISION SUPPORT",
                "disclaimer": DISCLAIMER, "data_boundary": DATA_BOUNDARY,
                "roles": ROLES, "now": SCENARIO_NOW, "server_time": datetime.now().astimezone().isoformat(timespec="seconds"),
                "bbox": [104.0, 2.0, 122.0, 23.0], "center": [12.5, 113.5],
                "model": "透明规则 + 加权启发式 + 人类授权",
            },
            "stats": self.stats,
            "countries": self.countries,
            "features": self.features,
            "sea_areas": self.sea_areas,
            "grid": self.grid,
            "vessel_classes": self.vessel_classes,
            "vessels": self.vessels,
            "reference_vessels": self.reference_vessels,
            "tracks": self.tracks,
            "incidents": [self.enrich_incident(i) for i in self.incidents],
            "legal": {
                "instruments": self.legal_instruments,
                "documents": self.legal_documents,
                "rules": self.legal_rules,
                "prohibited": self.prohibited,
                "catalog": self.legal_catalog,
            },
            "cognitive": {
                "narratives": self.narratives,
                "posts": self.posts,
                "graph": self.graph,
                "correlation": self.correlation,
            },
            "sources": self.sources,
            "weather": self.weather,
            "updated_at": self.updated_at,
        }
