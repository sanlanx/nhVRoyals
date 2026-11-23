"""LANHAI unit and HTTP integration tests (standard library only)."""
from __future__ import annotations

import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Isolate the SQLite database before importing any LANHAI module: config.py
# resolves LANHAI_DB at import time. Keep it inside the workspace so the DSH
# Windows file sandbox can create/read the SQLite WAL files.
_TEST_DIR = Path(__file__).resolve().parents[1] / "var" / "test"
_TEST_DIR.mkdir(parents=True, exist_ok=True)
os.environ["LANHAI_DB"] = str(_TEST_DIR / "test.db")

from lanhai.geo import haversine_nm, zone_for_distance, feature_rings, grid_cells
from lanhai.core import Dataset
from lanhai.legal import select
from lanhai.plan import generate_plan
from lanhai.agents import AgentRegistry, TaskCompiler
from lanhai.layers import ServiceContainer


class GeoAndEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = Dataset()

    def test_known_distance(self):
        # Hainan (Sanya) to Scarborough Shoal is roughly 480-520 nm.
        d = haversine_nm((18.25, 109.51), (15.15, 117.75))
        self.assertGreater(d, 430)
        self.assertLess(d, 560)

    def test_zone_entitlements(self):
        island = {"entitlement": "island_full"}
        rock = {"entitlement": "rock_12_24"}
        low = {"entitlement": "low_tide"}
        self.assertEqual(zone_for_distance(island, 6), "territorial")
        self.assertEqual(zone_for_distance(island, 18), "contiguous")
        self.assertEqual(zone_for_distance(island, 100), "eez")
        self.assertEqual(zone_for_distance(rock, 18), "contiguous")
        self.assertEqual(zone_for_distance(rock, 100), "high_seas")
        self.assertEqual(zone_for_distance(low, 6), "disputed")

    def test_feature_rings_are_bounded(self):
        f = self.ds.feature_map["F-RENAI"]
        rings = feature_rings(f)
        self.assertEqual([r["radius_nm"] for r in rings], [12, 24, 200])
        for ring in rings:
            self.assertGreater(len(ring["geometry"]), 32)

    def test_dataset_counts_and_tracks(self):
        self.assertGreaterEqual(len(self.ds.vessels), 30)
        self.assertGreaterEqual(len(self.ds.reference_vessels), 10)
        self.assertGreaterEqual(len(self.ds.features), 130)
        self.assertEqual(len(self.ds.tracks), len(self.ds.vessels))
        for v in self.ds.vessels:
            self.assertEqual(len(self.ds.tracks[v["id"]]["points"]), 49)
            self.assertFalse(self.ds.tracks[v["id"]]["synthetic"] is False)

    def test_threat_is_bounded_and_explained(self):
        for inc in self.ds.incidents:
            a = inc["assessment"]
            self.assertGreaterEqual(a["score"], 0)
            self.assertLessEqual(a["score"], 100)
            self.assertGreater(len(a["factors"]), 5)
            self.assertIn(a["tier_key"], {"low", "attention", "elevated", "high", "severe"})

    def test_warship_has_no_coercive_options(self):
        inc = next(i for i in self.ds.incidents if i["primary_vessel"]["category"] == "navy")
        pkg = select(inc["assessment"], self.ds.legal_rules, self.ds.prohibited)
        actions = {x["action"] for x in pkg["recommended"] + pkg["conditional"] + pkg["available"]}
        for a in ("board_inspect", "seize_detain", "expel"):
            self.assertNotIn(a, actions)

    def test_plan_is_dual_domain_and_guarded(self):
        inc = self.ds.incident_map["INC-009"]
        pkg = select(inc["assessment"], self.ds.legal_rules, self.ds.prohibited)
        plan = generate_plan(inc, inc["assessment"], pkg, ["intercept_stop", "expel", "public_evidence_package", "legal_position_brief", "hotline_deescalation"], {}, "staff")
        self.assertTrue(plan["selected_actions"]["physical"])
        self.assertTrue(plan["selected_actions"]["cognitive"])
        self.assertTrue(any(t["domain"] == "physical" for t in plan["tasks"]))
        self.assertTrue(any(t["domain"] == "cognitive" for t in plan["tasks"]))
        self.assertIn("不得散布虚假信息", "".join(plan["constraints"]))
        self.assertIn("协同指数", plan["effects"]["interpretation"])
        self.assertGreaterEqual(plan["effects"]["synergy_index"], 0)

    def test_grid(self):
        cells = grid_cells()
        self.assertGreater(len(cells), 50)
        self.assertTrue(all(c["id"].startswith("SCS-") for c in cells))

    def test_task_compiler_and_fallback(self):
        c = TaskCompiler(self.ds, None)
        self.assertFalse(c.registry.status["llm_available"])
        brief = c.parse("针对仁爱礁补给编队，生成24小时联合方案，避免登临，优先取证降级，中英双语，邀请第三方观察")
        self.assertEqual(brief["incident_id"], "INC-001")
        self.assertIn("avoid_boarding", brief["constraints"])
        self.assertEqual(brief["time_window_hours"], 24)
        task = c.run("针对仁爱礁补给编队，生成24小时联合方案，避免登临，优先取证降级，中英双语，邀请第三方观察", {}, "commander")
        self.assertTrue(task["plan"]["selected_actions"]["physical"])
        self.assertTrue(task["plan"]["selected_actions"]["cognitive"])
        self.assertIn("public_evidence_package", task["plan"]["selected_actions"]["cognitive"])
        self.assertEqual(len(task["agents"]), 8)
        self.assertTrue(all(a["mode"] in ("rule", "llm") for a in task["agents"]))


class LayeredArchitectureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = Dataset()
        cls.c = ServiceContainer(cls.ds, None)

    def test_data_normalization_and_fusion(self):
        n = self.c.data.normalize()
        self.assertGreater(n["counts"]["objects"], 300)
        self.assertGreater(n["counts"]["links"], 500)
        self.assertIn("feature", n["by_type"])
        self.assertIn("incident", n["by_type"])
        self.assertTrue(any(l["type"] == "involves" for l in n["links"]))

    def test_ontology_schema_and_actions(self):
        schema = self.c.ontology.schema()
        self.assertGreaterEqual(len(schema["object_types"]), 10)
        self.assertGreaterEqual(len(schema["actions"]), 4)
        self.assertGreaterEqual(len(schema["functions"]), 6)
        self.assertGreaterEqual(len(schema["rules"]), 5)
        out = self.c.ontology.execute_action("assess_incident", {"incident_id": "INC-001"}, "commander")
        self.assertIn("assessment", out)
        self.assertIn("legal", out)
        warned = self.c.ontology.call_function("warning_scan", {})
        self.assertGreater(warned["counts"]["total"], 0)

    def test_skills_and_orchestration(self):
        self.assertGreaterEqual(len(self.c.agents.skills_list()), 12)
        self.assertGreaterEqual(len(self.c.agents.orchestrations()), 4)
        run = self.c.agents.run("orch.watch_cycle", {}, "commander")
        self.assertEqual(run["status"], "completed")
        self.assertEqual(len(run["steps"]), 7)
        self.assertEqual(run["errors"], [])

    def test_business_warning_service(self):
        warnings = self.c.business.warning.active()
        self.assertGreater(warnings["counts"]["total"], 0)
        self.assertIn("items", warnings)
        self.assertTrue(all("severity" in x for x in warnings["items"]))


class ModelBindingTests(unittest.TestCase):
    """Prove that an OpenAI-compatible provider can be bound to a single Agent."""

    @classmethod
    def setUpClass(cls):
        class Mock(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def _json(self, obj):
                raw = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                self._json({"data": [{"id": "mock-model"}]})
            def do_POST(self):
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    self.rfile.read(length)
                except Exception:
                    pass
                self._json({"choices": [{"message": {"content": "MOCK-AGENT-OK"}}]})
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Mock)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_single_agent_can_bind_openai_compatible_model(self):
        cfg_path = Path(__file__).resolve().parents[1] / "var" / "test-agents.json"
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg = {
            "providers": {
                "mock": {
                    "type": "openai", "label": "Mock", "model": "mock-model",
                    "base_url": f"http://127.0.0.1:{self.port}/v1", "api_key_env": "",
                }
            },
            "agents": [{"id": "planner", "name": "Planner", "provider": "mock", "role": "test"}],
        }
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        reg = AgentRegistry(cfg_path)
        self.assertTrue(reg.status["llm_available"])
        client, meta = reg.client_for("planner")
        self.assertIsNotNone(client)
        self.assertEqual(meta["mode"], "llm")
        self.assertEqual(client.chat([{"role": "user", "content": "ping"}]), "MOCK-AGENT-OK")
        cfg_path.unlink(missing_ok=True)


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from lanhai import server
        cls.server_module = server
        cls.httpd = server.LanhaiServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        # The test database lives in the platform temp directory; leave it for
        # the OS/sandbox to clean up to avoid Windows WAL-file permission races.

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def get(self, path):
        with urllib.request.urlopen(self.url(path), timeout=15) as r:
            return r.status, json.load(r)

    def post(self, path, body, role="commander"):
        req = urllib.request.Request(
            self.url(path), data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-LANHAI-Role": role}, method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_health_and_bootstrap(self):
        status, health = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(health["ok"])
        status, boot = self.get("/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertIn("disclaimer", boot["meta"])
        self.assertGreater(len(boot["features"]), 50)
        self.assertGreater(len(boot["tracks"]), 20)

    def test_plan_workflow_and_permissions(self):
        status, d = self.post("/api/plans", {"incident_id": "INC-009"}, "staff")
        self.assertEqual(status, 201)
        pid = d["plan"]["id"]
        status, d = self.post(f"/api/plans/{pid}/decision", {"decision": "approved", "note": "test"}, "observer")
        self.assertEqual(status, 403)
        status, d = self.post(f"/api/plans/{pid}/decision", {"decision": "approved", "note": "test"}, "commander")
        self.assertEqual(status, 200)
        self.assertEqual(d["plan"]["status"], "approved")
        status, audit = self.get("/api/audit/verify")
        self.assertEqual(status, 200)
        self.assertTrue(audit["ok"])

    def test_assess_endpoint(self):
        status, d = self.post("/api/assess", {"incident_id": "INC-001"})
        self.assertEqual(status, 200)
        self.assertIn("assessment", d)
        self.assertIn("legal", d)

    def test_data_validation_and_export(self):
        status, d = self.get("/api/data/validate")
        self.assertEqual(status, 200)
        self.assertTrue(d["ok"])
        self.assertGreaterEqual(d["counts"]["features"], 130)
        status, v = self.get("/api/data/version")
        self.assertEqual(status, 200)
        self.assertTrue(v["version"].startswith("sha256:"))
        req = urllib.request.Request(self.url("/api/export/features.csv"))
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            self.assertEqual(r.status, 200)
            self.assertIn("name_zh", raw.decode("utf-8-sig").splitlines()[0])

    def test_v2_layered_endpoints_and_orchestration(self):
        status, arch = self.get("/api/v2/architecture")
        self.assertEqual(status, 200)
        self.assertEqual(len(arch["layers"]), 4)
        status, schema = self.get("/api/v2/ontology/schema")
        self.assertEqual(status, 200)
        self.assertGreater(len(schema["object_types"]), 10)
        status, skills = self.get("/api/v2/skills")
        self.assertEqual(status, 200)
        self.assertGreater(len(skills["skills"]), 12)
        status, run = self.post("/api/v2/orchestrations/orch.legal_review/run", {"context": {}}, "commander")
        self.assertEqual(status, 201)
        self.assertEqual(run["run"]["status"], "completed")
        self.assertGreater(len(run["run"]["steps"]), 0)

    def test_agents_and_task_endpoints(self):
        status, agents = self.get("/api/agents")
        self.assertEqual(status, 200)
        self.assertEqual(len(agents["agents"]), 8)
        self.assertIn("llm_available", agents)
        status, parsed = self.post("/api/tasks/parse", {"text": "针对仁爱礁补给编队生成24小时方案，避免登临，优先取证", "role": "staff"}, "staff")
        self.assertEqual(status, 200)
        self.assertEqual(parsed["brief"]["incident_id"], "INC-001")
        status, d = self.post("/api/tasks", {"text": "针对仁爱礁补给编队生成24小时方案，避免登临，优先取证", "role": "staff"}, "staff")
        self.assertEqual(status, 201)
        self.assertEqual(len(d["task"]["agents"]), 8)
        self.assertTrue(d["task"]["plan_id"].startswith("PLAN-"))
        status, listing = self.get("/api/tasks")
        self.assertEqual(status, 200)
        self.assertTrue(any(t["id"] == d["task"]["id"] for t in listing["tasks"]))


if __name__ == "__main__":
    unittest.main()
