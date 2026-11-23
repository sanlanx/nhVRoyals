"""Zero-dependency HTTP server and JSON API for LANHAI."""
from __future__ import annotations

import argparse
import gzip
import json
import mimetypes
import os
import sys
import time
import traceback
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import __product__, __tagline__, __version__
from .config import DATA_BOUNDARY, DISCLAIMER, HOST, PORT, ROLES, STATIC, CST
from .agents import TaskCompiler
from .core import Dataset
from .ingest import ingest_track, parse_track_csv, refresh_news, refresh_weather
from .layers import ServiceContainer
from .legal import select
from .plan import generate_plan, plan_markdown
from .refresh import read_status, refresh_all
from .store import Store
from .validation import dataset_version, validate

START_TS = time.time()
DATASET = Dataset()
STORE = Store()
COMPILER = TaskCompiler(DATASET, STORE)
CONTAINER = ServiceContainer(DATASET, STORE)


def _json_default(value: Any):
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"not serializable: {type(value)}")


class Handler(BaseHTTPRequestHandler):
    server_version = "Lanhai/" + __version__
    protocol_version = "HTTP/1.1"

    # ------------------------------------------------------------------ helpers
    def _role(self, body: dict | None = None) -> str:
        role = self.headers.get("X-LANHAI-Role", "")
        if not role and body:
            role = str(body.get("role", ""))
        return role if role in ROLES else "observer"

    def _send_json(self, data: Any, status: int = 200) -> None:
        payload = json.dumps(data, ensure_ascii=False, default=_json_default).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        self.end_headers()
        self.wfile.write(payload)

    def _send_bytes(self, payload: bytes, content_type: str, status: int = 200,
                    filename: str | None = None, cache: str = "no-store") -> None:
        compressible = content_type.startswith(("text/", "application/javascript", "application/json"))
        if compressible and len(payload) > 1024 and "gzip" in self.headers.get("Accept-Encoding", ""):
            payload = gzip.compress(payload, 6)
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        else:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", cache)
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self._security_headers()
        self.end_headers()
        self.wfile.write(payload)

    def _security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; connect-src 'self'; font-src 'self' data:; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
        )

    def _body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        if length > 8_000_000:
            raise ValueError("request body too large")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("body must be a JSON object")
        return data

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        status = str(args[1] if len(args) > 1 else "")
        if status.startswith(("4", "5")):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _error(self, msg: str, status: int = 400) -> None:
        self._send_json({"ok": False, "error": msg}, status)

    def _require_role(self, allowed: set[str]) -> bool:
        if self._role() not in allowed:
            self._error("当前角色无此权限；请切换为参谋/法制/指挥员。", 403)
            return False
        return True

    # ---------------------------------------------------------------------- GET
    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path in ("/api/health", "/api/healthz"):
                self._send_json({
                    "ok": True, "service": "lanhai", "version": __version__,
                    "product": __product__, "pid": os.getpid(),
                    "uptime_s": round(time.time() - START_TS, 1),
                    "weather_mode": DATASET.weather.get("mode"),
                    "audit": STORE.verify_audit(), "counts": STORE.counts(),
                    "dataset_updated_at": DATASET.updated_at,
                })
                return
            if path == "/api/v2/health":
                self._send_json(CONTAINER.health())
                return
            if path == "/api/v2/architecture":
                self._send_json(CONTAINER.architecture())
                return
            if path == "/api/v2/data/snapshot":
                self._send_json(CONTAINER.data.normalize())
                return
            if path == "/api/v2/data/sources":
                self._send_json({"sources": CONTAINER.data.sources(), "layer": "data"})
                return
            if path == "/api/v2/data/validate":
                self._send_json(CONTAINER.data.validate())
                return
            if path == "/api/v2/data/version":
                self._send_json(CONTAINER.data.version())
                return
            if path == "/api/v2/ontology/schema":
                self._send_json(CONTAINER.ontology.schema())
                return
            if path == "/api/v2/ontology/objects":
                typ = (query.get("type") or [None])[0]
                self._send_json({"items": CONTAINER.ontology.objects(typ), "type": typ,
                                 "counts": len(CONTAINER.ontology.objects(typ))})
                return
            if path.startswith("/api/v2/ontology/objects/"):
                oid = urllib.parse.unquote(path.split("/api/v2/ontology/objects/", 1)[1])
                obj = CONTAINER.ontology.object(oid)
                if not obj:
                    self._error("object not found", 404)
                    return
                self._send_json({"object": obj})
                return
            if path == "/api/v2/ontology/graph":
                typ = (query.get("type") or [None])[0]
                self._send_json(CONTAINER.ontology.graph(typ))
                return
            if path == "/api/v2/agents":
                self._send_json({"agents": CONTAINER.agents.agents(), "layer": "agent",
                                 "llm_available": CONTAINER.agents.registry.status.get("llm_available")})
                return
            if path == "/api/v2/skills":
                self._send_json({"skills": CONTAINER.agents.skills_list(), "layer": "agent"})
                return
            if path == "/api/v2/orchestrations":
                self._send_json({"orchestrations": CONTAINER.agents.orchestrations(), "layer": "agent"})
                return
            if path == "/api/v2/runs":
                self._send_json({"runs": CONTAINER.agents.runs(50)})
                return
            if path.startswith("/api/v2/runs/"):
                run = CONTAINER.agents.get_run(path.split("/api/v2/runs/", 1)[1])
                if not run:
                    self._error("run not found", 404)
                    return
                self._send_json({"run": run})
                return
            if path == "/api/v2/business/overview":
                self._send_json(CONTAINER.business.overview())
                return
            if path == "/api/v2/business/situation":
                self._send_json(CONTAINER.business.situation.overview())
                return
            if path == "/api/v2/business/threats":
                self._send_json(CONTAINER.business.threat.board())
                return
            if path.startswith("/api/v2/business/threats/"):
                iid = path.split("/api/v2/business/threats/", 1)[1]
                obj = CONTAINER.business.threat.get(iid)
                if not obj:
                    self._error("incident not found", 404)
                    return
                self._send_json({"incident": obj})
                return
            if path == "/api/v2/business/warnings":
                self._send_json(CONTAINER.business.warning.active())
                return
            if path == "/api/v2/business/legal":
                self._send_json(CONTAINER.business.legal.catalog())
                return
            if path == "/api/v2/business/cognitive":
                self._send_json(CONTAINER.business.cognitive.overview())
                return
            if path == "/api/v2/business/plans":
                self._send_json({"plans": CONTAINER.business.plans.list()})
                return
            if path == "/api/meta":
                self._send_json({
                    "product": __product__, "tagline": __tagline__, "version": __version__,
                    "disclaimer": DISCLAIMER, "data_boundary": DATA_BOUNDARY,
                    "roles": ROLES, "scenario": "2026-11 南海多域执法演练（合成）",
                    "classification": "PUBLIC DATA · SYNTHETIC SCENARIO · DECISION SUPPORT",
                })
                return
            if path == "/api/bootstrap":
                payload = DATASET.bootstrap()
                payload["plans"] = STORE.list_plans()
                payload["audit"] = STORE.list_audit(60)
                payload["ingest_runs"] = STORE.list_ingest(20)
                payload["counts"] = STORE.counts()
                payload["audit_integrity"] = STORE.verify_audit()
                payload["agents"] = COMPILER.registry.status
                payload["tasks"] = STORE.list_tasks(20)
                payload["validation"] = validate(DATASET)
                payload["data_status"] = read_status()
                self._send_json(payload)
                return
            if path == "/api/data/status":
                self._send_json({
                    "status": read_status(),
                    "validation": validate(DATASET),
                    "version": dataset_version(),
                    "weather_mode": DATASET.weather.get("mode"),
                    "live_posts": sum(1 for p in DATASET.posts if not p.get("synthetic")),
                    "synthetic_posts": sum(1 for p in DATASET.posts if p.get("synthetic")),
                })
                return
            if path == "/api/data/version":
                self._send_json(dataset_version())
                return
            if path == "/api/data/validate":
                self._send_json(validate(DATASET))
                return
            if path == "/api/export/features.csv":
                import csv, io
                buf = io.StringIO()
                cols = ["id", "name_zh", "name_en", "type", "lat", "lon", "controller", "claimants", "entitlement", "confidence", "data_status", "source_ids"]
                w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
                w.writeheader()
                for f in DATASET.features:
                    row = dict(f)
                    row["claimants"] = "|".join(f.get("claimants", []))
                    row["source_ids"] = "|".join(f.get("source_ids", []))
                    w.writerow(row)
                self._send_bytes(buf.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", filename="lanhai-features.csv")
                return
            if path == "/api/export/vessels.csv":
                import csv, io
                buf = io.StringIO()
                cols = ["id", "name", "operator", "flag", "category", "class_name", "mmsi", "status", "nearest_distance_nm"]
                w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
                w.writeheader()
                for v in DATASET.vessels:
                    w.writerow(v)
                self._send_bytes(buf.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", filename="lanhai-vessels.csv")
                return
            if path == "/api/agents":
                self._send_json(COMPILER.registry.status)
                return
            if path == "/api/tasks":
                self._send_json({"tasks": STORE.list_tasks(50)})
                return
            if path.startswith("/api/tasks/"):
                task_id = path.split("/")[-1]
                task = STORE.get_task(task_id)
                if not task:
                    self._error("task not found", 404)
                    return
                self._send_json({"task": task})
                return
            if path == "/api/stats":
                self._send_json({"stats": DATASET.stats, "counts": STORE.counts()})
                return
            if path == "/api/features":
                self._send_json({"features": DATASET.features, "total": len(DATASET.features)})
                return
            if path.startswith("/api/features/"):
                fid = path.split("/")[-1]
                f = DATASET.feature_map.get(fid)
                if not f:
                    self._error("feature not found", 404)
                    return
                nearby = [DATASET.vessel_map[v] for v in f.get("nearby_vessel_ids", []) if v in DATASET.vessel_map]
                self._send_json({"feature": f, "nearby_vessels": nearby,
                                 "incidents": [DATASET.enrich_incident(i) for i in DATASET.incidents if i.get("feature_id") == fid]})
                return
            if path == "/api/vessels":
                self._send_json({"vessels": DATASET.vessels, "total": len(DATASET.vessels),
                                 "reference_vessels": DATASET.reference_vessels})
                return
            if path == "/api/reference-vessels":
                self._send_json({"reference_vessels": DATASET.reference_vessels, "total": len(DATASET.reference_vessels)})
                return
            if path.startswith("/api/vessels/"):
                vid = path.split("/")[-1]
                v = DATASET.vessel_map.get(vid)
                if not v:
                    self._error("vessel not found", 404)
                    return
                self._send_json({"vessel": v, "track": DATASET.tracks.get(vid)})
                return
            if path == "/api/incidents":
                self._send_json({"incidents": [DATASET.enrich_incident(i) for i in DATASET.incidents]})
                return
            if path.startswith("/api/incidents/"):
                iid = path.split("/")[-1]
                inc = DATASET.incident_map.get(iid)
                if not inc:
                    self._error("incident not found", 404)
                    return
                self._send_json({"incident": DATASET.enrich_incident(inc)})
                return
            if path == "/api/legal":
                self._send_json({
                    "instruments": DATASET.legal_instruments,
                    "documents": DATASET.legal_documents,
                    "rules": DATASET.legal_rules,
                    "prohibited": DATASET.prohibited,
                    "catalog": DATASET.legal_catalog,
                })
                return
            if path == "/api/legal/rules":
                zone = (query.get("zone") or [""])[0]
                rules = [r for r in DATASET.legal_rules if not zone or r["zone"] == zone or r["zone"] == "any"]
                self._send_json({"rules": rules, "zone": zone, "total": len(rules)})
                return
            if path == "/api/cognitive":
                self._send_json({
                    "narratives": DATASET.narratives, "posts": DATASET.posts,
                    "graph": DATASET.graph, "correlation": DATASET.correlation,
                })
                return
            if path == "/api/sources":
                self._send_json({"sources": DATASET.sources, "ingest_runs": STORE.list_ingest(40)})
                return
            if path == "/api/weather":
                self._send_json(DATASET.weather)
                return
            if path == "/api/audit":
                self._send_json({"audit": STORE.list_audit(100), "integrity": STORE.verify_audit()})
                return
            if path == "/api/audit/verify":
                self._send_json(STORE.verify_audit())
                return
            if path == "/api/plans":
                self._send_json({"plans": STORE.list_plans()})
                return
            if path.startswith("/api/plans/") and path.endswith(".md"):
                pid = path.split("/")[-1][:-3]
                plan = STORE.get_plan(pid)
                if not plan:
                    self._error("plan not found", 404)
                    return
                md = plan_markdown(plan, DATASET.incident_map.get(plan["incident_id"]))
                self._send_bytes(md.encode("utf-8"), "text/markdown; charset=utf-8",
                                 filename=f"{pid}.md")
                return
            if path.startswith("/api/plans/"):
                pid = path.split("/")[-1]
                plan = STORE.get_plan(pid)
                if not plan:
                    self._error("plan not found", 404)
                    return
                self._send_json({"plan": plan, "incident": DATASET.enrich_incident(DATASET.incident_map[plan["incident_id"]])})
                return
            if path.startswith("/api/export/plans/") and path.endswith(".json"):
                pid = path.split("/")[-1][:-5]
                plan = STORE.get_plan(pid)
                if not plan:
                    self._error("plan not found", 404)
                    return
                self._send_bytes(json.dumps(plan, ensure_ascii=False, indent=2).encode("utf-8"),
                                 "application/json; charset=utf-8", filename=f"{pid}.json")
                return
            if path == "/api/search":
                q = (query.get("q") or [""])[0]
                self._send_json({"query": q, "results": DATASET.search(q)})
                return
            self._serve_static(path)
        except BrokenPipeError:
            return
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._error(f"internal error: {exc}", 500)

    # --------------------------------------------------------------------- POST
    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            body = self._body()
            if path.startswith("/api/v2/orchestrations/") and path.endswith("/run"):
                if not self._require_role({"staff", "legal", "commander"}):
                    return
                oid = path[len("/api/v2/orchestrations/"):-len("/run")]
                try:
                    run = CONTAINER.agents.run(oid, body.get("context") or {}, self._role())
                    self._send_json({"ok": True, "run": run}, 201)
                except KeyError as exc:
                    self._error(str(exc), 404)
                except PermissionError as exc:
                    self._error(str(exc), 403)
                except ValueError as exc:
                    self._error(str(exc), 400)
                return
            if path == "/api/v2/skills":
                if not self._require_role({"commander"}):
                    return
                try:
                    skill = CONTAINER.agents.skills.register(body.get("skill") or body)
                    self._send_json({"ok": True, "skill": skill}, 201)
                except (ValueError, PermissionError) as exc:
                    self._error(str(exc), 400)
                return
            if path.startswith("/api/v2/skills/") and path.endswith("/enable"):
                if not self._require_role({"commander"}):
                    return
                sid = path[len("/api/v2/skills/"):-len("/enable")]
                try:
                    skill = CONTAINER.agents.skills.set_enabled(sid, bool(body.get("enabled", True)))
                    self._send_json({"ok": True, "skill": skill})
                except KeyError as exc:
                    self._error(str(exc), 404)
                return
            if path.startswith("/api/v2/agents/") and path.endswith("/configure"):
                if not self._require_role({"commander"}):
                    return
                aid = path[len("/api/v2/agents/"):-len("/configure")]
                try:
                    agent = CONTAINER.agents.configure_agent(aid, str(body.get("provider", "")), body.get("model"), self._role())
                    self._send_json({"ok": True, "agent": agent})
                except KeyError as exc:
                    self._error(str(exc), 404)
                except (ValueError, PermissionError) as exc:
                    self._error(str(exc), 400)
                return
            if path.startswith("/api/v2/ontology/actions/"):
                aid = path[len("/api/v2/ontology/actions/"):]
                try:
                    out = CONTAINER.ontology.execute_action(aid, body.get("params") or body, self._role())
                    self._send_json({"ok": True, "result": out})
                except KeyError as exc:
                    self._error(str(exc), 404)
                except PermissionError as exc:
                    self._error(str(exc), 403)
                except ValueError as exc:
                    self._error(str(exc), 400)
                return
            if path.startswith("/api/v2/ontology/functions/"):
                fid = path[len("/api/v2/ontology/functions/"):]
                try:
                    out = CONTAINER.ontology.call_function(fid, body)
                    self._send_json({"ok": True, "result": out})
                except KeyError as exc:
                    self._error(str(exc), 404)
                return
            if path == "/api/v2/ontology/rules":
                if not self._require_role({"commander"}):
                    return
                try:
                    CONTAINER.ontology.register_rule(body.get("rule") or body)
                    self._send_json({"ok": True, "schema": CONTAINER.ontology.schema()})
                except (ValueError, KeyError) as exc:
                    self._error(str(exc), 400)
                return
            if path == "/api/v2/data/refresh":
                if not self._require_role({"staff", "legal", "commander"}):
                    return
                try:
                    status = CONTAINER.data.refresh(include_news=bool(body.get("news", False)))
                    CONTAINER.ontology.refresh()
                    self._send_json({"ok": status.get("ok"), "status": status,
                                     "validation": CONTAINER.data.validate()})
                except Exception as exc:  # noqa: BLE001
                    self._error(str(exc), 502)
                return
            if path == "/api/tasks/parse":
                text = str(body.get("text", "")).strip()
                if not text:
                    self._error("text is required", 400)
                    return
                self._send_json({"ok": True, "brief": COMPILER.parse(text)})
                return
            if path == "/api/tasks":
                if not self._require_role({"staff", "legal", "commander"}):
                    return
                text = str(body.get("text", "")).strip()
                if not text:
                    self._error("text is required", 400)
                    return
                task = COMPILER.run(text, body.get("options") if isinstance(body.get("options"), dict) else {},
                                    self._role())
                self._send_json({"ok": True, "task": task}, 201)
                return
            if path == "/api/assess":
                iid = str(body.get("incident_id", ""))
                inc = DATASET.incident_map.get(iid)
                if not inc:
                    self._error("incident not found", 404)
                    return
                assessment = DATASET.assessments[iid]
                package = select(assessment, DATASET.legal_rules, DATASET.prohibited,
                                 body.get("actions") if isinstance(body.get("actions"), list) else None)
                self._send_json({"ok": True, "incident_id": iid, "assessment": assessment, "legal": package})
                return
            if path == "/api/plans":
                if not self._require_role({"staff", "legal", "commander"}):
                    return
                iid = str(body.get("incident_id", ""))
                inc = DATASET.incident_map.get(iid)
                if not inc:
                    self._error("incident not found", 404)
                    return
                actions = body.get("actions") or body.get("selected_actions")
                if actions is not None and not isinstance(actions, list):
                    self._error("actions must be a list")
                    return
                assessment = DATASET.assessments[iid]
                package = select(assessment, DATASET.legal_rules, DATASET.prohibited, actions)
                plan = generate_plan(inc, assessment, package, actions, body.get("options") or {}, self._role())
                if self._role() == "legal":
                    plan["legal_review"] = {"reviewed_by": "legal", "status": "recommended",
                                            "note": "法制角色生成，仍需指挥员批准。"}
                stored = STORE.save_plan(plan, self._role())
                self._send_json({"ok": True, "plan": stored}, 201)
                return
            if path.startswith("/api/plans/") and path.endswith("/decision"):
                if not self._require_role({"commander"}):
                    return
                pid = path.split("/")[-2]
                decision = str(body.get("decision", ""))
                note = str(body.get("note", ""))[:1000]
                plan = STORE.approve_plan(pid, self._role(), decision, note)
                if not plan:
                    self._error("plan not found", 404)
                    return
                self._send_json({"ok": True, "plan": plan,
                                 "note": "批准仅表示参谋产品进入人工执行审查，不构成执法命令。" if decision == "approved" else "已驳回。"})
                return
            if path == "/api/data/refresh":
                if not self._require_role({"staff", "legal", "commander"}):
                    return
                status = refresh_all(DATASET, STORE, include_news=bool(body.get("news", True)))
                CONTAINER.ontology.refresh()
                self._send_json({"ok": status["ok"], "status": status,
                                 "validation": status["validation"]})
                return
            if path == "/api/ingest/weather":
                if not self._require_role({"staff", "legal", "commander"}):
                    return
                weather = refresh_weather(DATASET, STORE)
                CONTAINER.ontology.refresh()
                self._send_json({"ok": True, "weather": weather})
                return
            if path == "/api/ingest/news":
                if not self._require_role({"staff", "legal", "commander"}):
                    return
                result = refresh_news(DATASET, str(body.get("query") or "South China Sea"),
                                      int(body.get("limit") or 12), STORE)
                CONTAINER.ontology.refresh()
                self._send_json(result, 200 if result.get("ok") else 502)
                return
            if path == "/api/ingest/track":
                if not self._require_role({"staff", "commander"}):
                    return
                result = ingest_track(DATASET, str(body.get("vessel_id", "")), body.get("points") or [], STORE)
                CONTAINER.ontology.refresh()
                self._send_json(result)
                return
            if path == "/api/ingest/csv":
                if not self._require_role({"staff", "commander"}):
                    return
                pts = parse_track_csv(str(body.get("csv", "")))
                result = ingest_track(DATASET, str(body.get("vessel_id", "")), pts, STORE)
                self._send_json(result)
                return
            self._error("not found", 404)
        except BrokenPipeError:
            return
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._error(f"internal error: {exc}", 500)

    # -------------------------------------------------------------------- static
    def _serve_static(self, path: str) -> None:
        if path == "/":
            rel = "index.html"
        elif path == "/favicon.ico":
            rel = "favicon.svg"
        else:
            rel = path.lstrip("/")
        target = (STATIC / rel).resolve()
        try:
            target.relative_to(STATIC.resolve())
        except ValueError:
            self._error("forbidden", 403)
            return
        if not target.is_file():
            if "." not in rel:
                target = STATIC / "index.html"
            else:
                self._error("not found", 404)
                return
        ctype, _ = mimetypes.guess_type(str(target))
        ctype = ctype or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        cache = "no-store" if target.suffix in (".html", ".js", ".css") else "public, max-age=3600"
        self._send_bytes(target.read_bytes(), ctype, cache=cache)


class LanhaiServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main() -> None:
    parser = argparse.ArgumentParser(description="LANHAI maritime decision-support demo")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args()
    server = LanhaiServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}"
    print(f"{__product__} v{__version__} — {__tagline__}")
    print(f"listening: {url}")
    print(f"health:    {url}/api/health")
    print("boundary:  public data · synthetic scenario · human-in-the-loop · not an operational system")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
