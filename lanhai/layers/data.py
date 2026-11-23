"""Data layer: collection, normalization, provenance, validation and fusion.

The existing Dataset is the offline/cached substrate. This layer gives it a
stable interface and emits a canonical object/link stream for the dynamic
ontology layer, so downstream layers never read raw files directly.
"""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime
from typing import Any

from ..config import CST
from ..ingest import ingest_track, refresh_news, refresh_weather
from ..refresh import read_status, refresh_all
from ..validation import dataset_version, validate


def _obj_id(kind: str, ident: str) -> str:
    return f"{kind}:{ident}"


class DataLayer:
    layer = "data"

    def __init__(self, dataset, store=None):
        self.dataset = dataset
        self.store = store
        self._lock = threading.RLock()
        self._cache_key = None
        self._cache: dict | None = None

    # ------------------------------------------------------------------ ports
    def snapshot(self):
        return self.dataset

    def sources(self) -> list[dict]:
        status = read_status() or {}
        by_id = {}
        for s in self.dataset.sources:
            by_id[s["id"]] = {
                **s,
                "freshness": "unknown",
                "last_success": None,
                "last_error": None,
            }
        wx = self.dataset.weather or {}
        if "S-WEATHER" in by_id:
            age = self._age_hours(wx.get("generated_at"))
            by_id["S-WEATHER"].update({
                "freshness": "fresh" if age is not None and age <= 12 else "stale",
                "last_success": wx.get("generated_at"),
                "age_hours": age,
            })
        if "S-GDELT" in by_id:
            live = [p for p in self.dataset.posts if not p.get("synthetic")]
            by_id["S-GDELT"].update({
                "freshness": "fresh" if live else "cache_only",
                "last_success": max((p.get("published_at") for p in live), default=None),
                "live_items": len(live),
            })
        if "S-OSM" in by_id:
            by_id["S-OSM"].update({"freshness": "bundled", "last_success": None})
        if status.get("errors"):
            for err in status["errors"]:
                sid = "S-WEATHER" if err.startswith("weather") else "S-GDELT"
                if sid in by_id:
                    by_id[sid]["last_error"] = err
        return sorted(by_id.values(), key=lambda s: s.get("reliability", 0), reverse=True)

    def validate(self) -> dict:
        return validate(self.dataset)

    def version(self) -> dict:
        return dataset_version()

    def refresh(self, include_news: bool = False) -> dict:
        with self._lock:
            result = refresh_all(self.dataset, self.store, include_news=include_news)
            self._cache_key = None
            self._cache = None
            return result

    def refresh_weather(self) -> dict:
        with self._lock:
            result = refresh_weather(self.dataset, self.store)
            self._cache_key = None
            self._cache = None
            return result

    def refresh_news(self, query: str = "South China Sea", limit: int = 20) -> dict:
        with self._lock:
            result = refresh_news(self.dataset, query, limit, self.store)
            self._cache_key = None
            self._cache = None
            return result

    def ingest_track(self, vessel_id: str, points: list[dict]) -> dict:
        with self._lock:
            result = ingest_track(self.dataset, vessel_id, points, self.store)
            self._cache_key = None
            self._cache = None
            return result

    # --------------------------------------------------------------- fusion
    def normalize(self) -> dict:
        """Canonical objects + links, cached by dataset state."""
        key = f"{self.dataset.updated_at}|{len(self.dataset.features)}|{len(self.dataset.vessels)}|{len(self.dataset.posts)}"
        with self._lock:
            if self._cache_key == key and self._cache:
                return self._cache
            objects: dict[str, dict] = {}
            links: list[dict] = []

            def add(kind, ident, label, props, source_ids=None, confidence=None):
                oid = _obj_id(kind, ident)
                objects[oid] = {
                    "id": oid, "type": kind, "label": label,
                    "properties": props or {}, "source_ids": source_ids or [],
                    "confidence": confidence,
                }
                return oid

            def link(kind, src, dst, props=None):
                if src in objects and dst in objects:
                    links.append({
                        "id": f"link:{kind}:{len(links)}",
                        "type": kind, "from": src, "to": dst, "properties": props or {},
                    })

            # countries
            for c in self.dataset.countries:
                add("country", c["id"], c["name"], {
                    "name_en": c.get("name_en"), "region": c.get("region"),
                    "status": c.get("status"), "color": c.get("color"),
                    "capital": c.get("capital"), "claim_position": c.get("claim_position"),
                }, c.get("sources"))

            # sea areas
            for a in self.dataset.sea_areas:
                add("sea_area", a["id"], a["name"], {
                    "code": a.get("code"), "risk": a.get("risk"), "color": a.get("color"),
                    "description": a.get("description"), "feature_ids": a.get("feature_ids", []),
                })

            # features
            for f in self.dataset.features:
                fid = add("feature", f["id"], f["name_zh"], {
                    "name_en": f.get("name_en"), "type": f.get("type"),
                    "lat": f.get("lat"), "lon": f.get("lon"),
                    "controller": f.get("controller"), "controller_name": f.get("controller_name"),
                    "claimants": f.get("claimants", []), "claimant_names": f.get("claimant_names", []),
                    "entitlement": f.get("entitlement"), "entitlement_label": f.get("entitlement_label"),
                    "strategic_value": f.get("strategic_value"), "confidence": f.get("confidence"),
                    "data_status": f.get("data_status", "curated"), "note": f.get("note"),
                    "facilities": f.get("facilities"), "incident_ids": f.get("incident_ids", []),
                    "nearby_vessel_ids": f.get("nearby_vessel_ids", []),
                }, f.get("source_ids"), f.get("confidence"))
                for c in f.get("claimants", []):
                    link("claimed_by", fid, _obj_id("country", c))
                if f.get("controller") in {x["id"] for x in self.dataset.countries}:
                    link("controlled_by", fid, _obj_id("country", f["controller"]))
                if f.get("sea_area"):
                    link("located_in", fid, _obj_id("sea_area", f["sea_area"]["id"]))

            # classes
            for c in self.dataset.vessel_classes:
                cid = add("vessel_class", c["id"], c.get("name", c["id"]), {
                    "category": c.get("category"), "country": c.get("country"),
                    "displacement_t": c.get("displacement_t"), "length_m": c.get("length_m"),
                    "max_speed_kn": c.get("max_speed_kn"), "capabilities": c.get("capabilities", []),
                    "constraints": c.get("constraints", []), "confidence": c.get("confidence"),
                }, c.get("source_ids"), c.get("confidence"))
                if c.get("country") in {x["id"] for x in self.dataset.countries}:
                    link("operated_by", cid, _obj_id("country", c["country"]))

            # vessels
            for v in self.dataset.vessels:
                vid = add("vessel", v["id"], v["name"], {
                    "name_en": v.get("name_en"), "operator": v.get("operator"),
                    "flag": v.get("flag"), "category": v.get("category"),
                    "class_id": v.get("class_id"), "status": v.get("status"),
                    "mission": v.get("mission"), "mmsi": v.get("mmsi"),
                    "homeport": v.get("homeport"), "position": v.get("position"),
                    "nearest_feature": v.get("nearest_feature"),
                    "nearest_distance_nm": v.get("nearest_distance_nm"),
                    "zone": v.get("zone"), "track_summary": v.get("track_summary"),
                    "synthetic": True, "confidence": v.get("confidence"),
                }, v.get("source_ids"), v.get("confidence"))
                link("instance_of", vid, _obj_id("vessel_class", v.get("class_id", "")))
                link("flags", vid, _obj_id("country", v.get("flag", "")))
                if v.get("nearest_feature"):
                    link("near", vid, _obj_id("feature", v["nearest_feature"]["id"]),
                         {"distance_nm": v.get("nearest_distance_nm")})

            # reference hulls
            for r in self.dataset.reference_vessels:
                rid = add("reference_vessel", r["id"], r["name"], {
                    "hull": r.get("hull"), "operator": r.get("operator"), "flag": r.get("flag"),
                    "category": r.get("category"), "class_id": r.get("class_id"),
                    "commissioned": r.get("commissioned"), "displacement_t": r.get("displacement_t"),
                    "length_m": r.get("length_m"), "source_url": r.get("source_url"),
                    "confidence": r.get("confidence"), "synthetic": False,
                }, r.get("source_ids"), r.get("confidence"))
                link("instance_of", rid, _obj_id("vessel_class", r.get("class_id", "")))
                link("flags", rid, _obj_id("country", r.get("flag", "")))

            # incidents
            for i in self.dataset.incidents:
                iid = add("incident", i["id"], i["title"], {
                    "summary": i.get("summary"), "status": i.get("status"),
                    "started_at": i.get("started_at"), "feature_id": i.get("feature_id"),
                    "vessel_ids": i.get("vessel_ids", []), "behaviors": i.get("behaviors", []),
                    "tier": i.get("assessment", {}).get("tier"),
                    "score": i.get("assessment", {}).get("score"),
                    "zone": i.get("assessment", {}).get("zone"),
                    "synthetic": i.get("synthetic", True),
                }, i.get("source_ids"))
                link("located_at", iid, _obj_id("feature", i.get("feature_id", "")))
                for vid in i.get("vessel_ids", []):
                    link("involves", iid, _obj_id("vessel", vid))

            # legal
            for r in self.dataset.legal_rules:
                rid = add("legal_rule", r["id"], r["title"], {
                    "zone": r.get("zone"), "domain": r.get("domain"),
                    "action": r.get("action"), "threat_min": r.get("threat_min"),
                    "threat_max": r.get("threat_max"), "conditions": r.get("conditions"),
                    "constraints": r.get("constraints"), "authority": r.get("authority"),
                    "legal_basis": r.get("legal_basis", []), "severity": r.get("severity"),
                })
            for inst in self.dataset.legal_instruments:
                add("legal_instrument", inst["id"], inst["title"], {
                    "short": inst.get("short"), "adopted": inst.get("adopted"),
                    "in_force": inst.get("in_force"), "publisher": inst.get("publisher"),
                    "url": inst.get("url"), "local_files": inst.get("local_files", []),
                    "note": inst.get("note"),
                })

            # Rules were created before instruments; add citation links now that
            # both ends exist.
            for r in self.dataset.legal_rules:
                rid = _obj_id("legal_rule", r["id"])
                basis = " ".join(r.get("legal_basis", []))
                if "UNCLOS" in basis:
                    link("cites", rid, _obj_id("legal_instrument", "UNCLOS"))
                if "海警法" in basis or "CCGL2021" in basis:
                    link("cites", rid, _obj_id("legal_instrument", "CCGL2021"))

            # narratives/posts
            for n in self.dataset.narratives:
                nid = add("narrative", n["id"], n["title"], {
                    "frame": n.get("frame"), "volume": n.get("volume"), "tone": n.get("tone"),
                    "trend": n.get("trend"), "source_count": n.get("source_count"),
                    "countries": n.get("countries", []), "summary": n.get("summary"),
                })
                for c in n.get("countries", []):
                    link("resonates_in", nid, _obj_id("country", c))
            for s in self.dataset.sources:
                add("source", s["id"], s.get("name", s["id"]), {
                    "org": s.get("org"), "type": s.get("type"), "status": s.get("status"),
                    "url": s.get("url"), "reliability": s.get("reliability"),
                    "license": s.get("license"),
                })
            for p in self.dataset.posts:
                pid = add("post", p["id"], p.get("title", p["id"]), {
                    "outlet": p.get("outlet"), "country": p.get("country"),
                    "published_at": p.get("published_at"), "tone": p.get("tone"),
                    "synthetic": p.get("synthetic", True), "url": p.get("url"),
                    "excerpt": p.get("excerpt"), "reliability": p.get("reliability"),
                }, [p.get("source_id")] if p.get("source_id") else [])
                if p.get("source_id"):
                    link("published_by", pid, _obj_id("source", p["source_id"]))
                for nid in p.get("narrative_ids", []):
                    link("frames", pid, _obj_id("narrative", nid))
                for fid in p.get("feature_ids", []):
                    link("mentions", pid, _obj_id("feature", fid))
                for vid in p.get("vessel_ids", []):
                    link("mentions", pid, _obj_id("vessel", vid))

            by_type: dict[str, int] = {}
            for o in objects.values():
                by_type[o["type"]] = by_type.get(o["type"], 0) + 1
            result = {
                "objects": list(objects.values()),
                "links": links,
                "by_type": by_type,
                "counts": {
                    "objects": len(objects), "links": len(links),
                    "object_types": len(by_type),
                    "link_types": len({l["type"] for l in links}),
                },
                "version": dataset_version()["version"],
                "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
                "method": "公开/合成实体标准化 + 关系推断；关系不等于事实裁决。",
            }
            self._cache_key = key
            self._cache = result
            return result

    def search(self, query: str) -> list[dict]:
        return self.dataset.search(query)

    def status(self) -> dict:
        return {
            "layer": self.layer,
            "dataset_version": dataset_version(),
            "sources": len(self.dataset.sources),
            "objects": self.normalize()["counts"]["objects"],
            "weather": self.dataset.weather.get("mode"),
            "data_status": read_status(),
            "last_updated": self.dataset.updated_at,
        }

    @staticmethod
    def _age_hours(value):
        if not value:
            return None
        try:
            dt = datetime.fromisoformat(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=CST)
            return round((datetime.now(CST) - dt).total_seconds() / 3600, 1)
        except Exception:
            return None
