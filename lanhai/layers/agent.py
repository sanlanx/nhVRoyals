"""Agent management layer: definitions, capabilities, skills, orchestration.

Skills are JSON-defined and dynamically loaded. A skill may call an ontology
function/action, a data operation, or the legacy natural-language task compiler.
The orchestrator executes a DAG and persists every run.
"""
from __future__ import annotations

import copy
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any

from ..agents import AgentRegistry, TaskCompiler
from ..config import CST, VAR

ROLE_LEVEL = {"observer": 0, "staff": 1, "legal": 2, "commander": 3}
SKILLS_PATH = Path(__file__).resolve().parents[1] / "config" / "skills.json"
ORCH_PATH = Path(__file__).resolve().parents[1] / "config" / "orchestrations.json"
SKILL_EXTRA = VAR / "skills_extra.json"
AGENT_OVERRIDES = VAR / "agent_overrides.json"


def _now():
    return datetime.now(CST).isoformat(timespec="seconds")


def _resolve(value, outputs: dict, context: dict):
    """Resolve ${node.path}, ${context.path} and nested templates."""
    if isinstance(value, dict):
        return {k: _resolve(v, outputs, context) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(v, outputs, context) for v in value]
    if not isinstance(value, str):
        return value
    if value.startswith("${") and value.endswith("}"):
        expr = value[2:-1]
        root_name, _, path = expr.partition(".")
        base = context if root_name == "context" else outputs.get(root_name)
        if base is None:
            return None
        cur = base
        for part in path.split(".") if path else []:
            if isinstance(cur, dict):
                cur = cur.get(part)
            elif isinstance(cur, list):
                try:
                    cur = cur[int(part)]
                except Exception:
                    return None
            else:
                return None
        return copy.deepcopy(cur)
    # Embedded interpolation for simple values
    if "${" in value:
        def repl(m):
            expr = m.group(1)
            root_name, _, path = expr.partition(".")
            base = context if root_name == "context" else outputs.get(root_name)
            cur = base
            for part in path.split(".") if path else []:
                if isinstance(cur, dict):
                    cur = cur.get(part)
                elif isinstance(cur, list):
                    try:
                        cur = cur[int(part)]
                    except Exception:
                        return ""
                else:
                    return ""
            return str(cur)
        import re
        return re.sub(r"\$\{([^}]+)\}", repl, value)
    return value


class SkillRegistry:
    def __init__(self, ontology, data, store=None):
        self.ontology = ontology
        self.data = data
        self.store = store
        self._lock = threading.RLock()
        self.skills: dict[str, dict] = {}
        self._load()

    def _load(self):
        base = json.loads(SKILLS_PATH.read_text(encoding="utf-8"))
        for skill in base.get("skills", []):
            self.skills[skill["id"]] = {**skill, "enabled": skill.get("enabled", True), "origin": "builtin"}
        if SKILL_EXTRA.exists():
            try:
                extra = json.loads(SKILL_EXTRA.read_text(encoding="utf-8"))
                for skill in extra.get("skills", []):
                    self.skills[skill["id"]] = {**skill, "origin": "dynamic"}
            except Exception:
                pass
        for d in (Path(__file__).resolve().parents[1] / "config" / "skills.d",):
            if d.is_dir():
                for p in sorted(d.glob("*.json")):
                    try:
                        item = json.loads(p.read_text(encoding="utf-8"))
                        items = item.get("skills", [item])
                        for skill in items:
                            if skill.get("id"):
                                self.skills[skill["id"]] = {**skill, "enabled": skill.get("enabled", True), "origin": "plugin:" + p.name}
                    except Exception:
                        continue

    def _validate(self, skill: dict):
        if not skill.get("id") or not skill.get("name"):
            raise ValueError("skill requires id and name")
        kind = skill.get("kind")
        if kind not in ("function", "action", "task", "data"):
            raise ValueError("skill kind must be function/action/task/data")
        if kind in ("function", "action"):
            target = skill.get("target")
            valid = self.ontology.functions if kind == "function" else self.ontology.actions
            if target not in valid:
                raise ValueError(f"unknown ontology {kind} {target}")
        if kind == "task" and skill.get("target") != "task_compiler":
            raise ValueError("task skill target must be task_compiler")

    def register(self, skill: dict) -> dict:
        with self._lock:
            self._validate(skill)
            item = {**skill, "enabled": skill.get("enabled", True), "origin": "dynamic"}
            self.skills[item["id"]] = item
            self._persist()
            return self.describe_one(item["id"])

    def set_enabled(self, skill_id: str, enabled: bool):
        with self._lock:
            if skill_id not in self.skills:
                raise KeyError("skill not found")
            self.skills[skill_id]["enabled"] = bool(enabled)
            self._persist()
            return self.describe_one(skill_id)

    def _persist(self):
        extra = {k: v for k, v in self.skills.items() if v.get("origin") == "dynamic"}
        SKILL_EXTRA.parent.mkdir(parents=True, exist_ok=True)
        SKILL_EXTRA.write_text(json.dumps({"version": "1.0", "skills": list(extra.values())}, ensure_ascii=False, indent=2), encoding="utf-8")

    def get(self, skill_id: str) -> dict | None:
        s = self.skills.get(skill_id)
        return s if s and s.get("enabled", True) else None

    def describe_one(self, skill_id: str) -> dict:
        s = self.skills[skill_id]
        return {k: v for k, v in s.items() if k not in ("enabled",)}

    def describe(self, capability: str | None = None) -> list[dict]:
        items = [s for s in self.skills.values() if s.get("enabled", True)]
        if capability:
            items = [s for s in items if s.get("capability") == capability or capability in s.get("capabilities", [])]
        return sorted([{k: v for k, v in s.items() if k not in ("enabled",)} for s in items], key=lambda x: x["id"])

    def select(self, capability: str) -> list[dict]:
        return self.describe(capability)


class SkillExecutor:
    def __init__(self, ontology, data, store=None):
        self.ontology = ontology
        self.data = data
        self.store = store

    def execute(self, skill: dict, inputs: dict, actor: str, context: dict) -> dict:
        required = skill.get("requires_role")
        if required and ROLE_LEVEL.get(actor, 0) < ROLE_LEVEL.get(required, 1):
            raise PermissionError(f"role {actor} cannot run {skill['id']}")
        started = time.time()
        try:
            kind = skill.get("kind")
            target = skill.get("target")
            if kind == "function":
                out = self.ontology.call_function(target, inputs)
            elif kind == "action":
                out = self.ontology.execute_action(target, inputs, actor)
            elif kind == "task":
                text = inputs.get("text") or context.get("text") or ""
                if not text:
                    raise ValueError("task skill requires text")
                compiler = TaskCompiler(self.data.snapshot(), self.store)
                out = {"task": compiler.run(text, inputs.get("options") or {}, actor)}
            elif kind == "data":
                op = target or "status"
                if op == "sources":
                    out = {"sources": self.data.sources()}
                elif op == "validate":
                    out = self.data.validate()
                elif op == "version":
                    out = self.data.version()
                elif op == "refresh":
                    out = self.data.refresh(include_news=bool(inputs.get("news", False)))
                else:
                    out = self.data.status()
            else:
                raise ValueError("unsupported skill kind")
            return {"status": "ok", "skill": skill["id"], "output": out,
                    "duration_ms": int((time.time() - started) * 1000)}
        except Exception as exc:  # noqa: BLE001
            return {"status": "error", "skill": skill["id"], "error": str(exc)[:500],
                    "duration_ms": int((time.time() - started) * 1000)}


class Orchestrator:
    def __init__(self, skills: SkillRegistry, executor: SkillExecutor, store=None):
        self.skills = skills
        self.executor = executor
        self.store = store
        self._lock = threading.RLock()
        self.orchestrations = {}
        self._load()

    def _load(self):
        data = json.loads(ORCH_PATH.read_text(encoding="utf-8"))
        for o in data.get("orchestrations", []):
            self.orchestrations[o["id"]] = o

    def _validate(self, o: dict):
        ids = {n["id"] for n in o.get("nodes", [])}
        if not ids:
            raise ValueError("orchestration has no nodes")
        for n in o["nodes"]:
            if not self.skills.get(n.get("skill", "")):
                raise ValueError(f"unknown/disabled skill {n.get('skill')}")
            for dep in n.get("after", []):
                if dep not in ids:
                    raise ValueError(f"unknown dependency {dep}")
        # cycle check
        rem = {n["id"]: set(n.get("after", [])) for n in o["nodes"]}
        while rem:
            ready = [k for k, v in rem.items() if not v]
            if not ready:
                raise ValueError("orchestration cycle detected")
            for k in ready:
                rem.pop(k)
            for v in rem.values():
                v.difference_update(ready)

    def list(self) -> list[dict]:
        return sorted(self.orchestrations.values(), key=lambda x: x["id"])

    def get(self, oid: str) -> dict | None:
        return self.orchestrations.get(oid)

    def run(self, oid: str, context: dict | None = None, actor: str = "observer", parallel: bool = True) -> dict:
        o = self.orchestrations.get(oid)
        if not o:
            raise KeyError("orchestration not found")
        self._validate(o)
        context = context or {}
        run_id = "RUN-" + datetime.now(CST).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4].upper()
        started = _now()
        outputs: dict[str, Any] = {}
        steps: list[dict] = []
        done: set[str] = set()
        pending = {n["id"]: dict(n) for n in o["nodes"]}
        errors = []
        with self._lock:
            while pending:
                ready = [k for k, n in pending.items() if all(d in done for d in n.get("after", []))]
                if not ready:
                    raise ValueError("orchestration stalled")
                # Execute independent ready nodes in parallel; writes are still
                # constrained by per-skill role checks.
                results = []
                if parallel and len(ready) > 1:
                    with ThreadPoolExecutor(max_workers=min(4, len(ready))) as ex:
                        futs = {ex.submit(self._run_node, pending[k], outputs, context, actor): k for k in ready}
                        for fut in as_completed(futs):
                            k = futs[fut]
                            results.append((k, fut.result()))
                else:
                    for k in ready:
                        results.append((k, self._run_node(pending[k], outputs, context, actor)))
                for k, res in results:
                    steps.append(res)
                    outputs[k] = res.get("output")
                    done.add(k)
                    pending.pop(k, None)
                    if res["status"] != "ok":
                        errors.append({"node": k, "error": res.get("error")})
        status = "completed" if not errors else ("partial" if any(s["status"] == "ok" for s in steps) else "failed")
        run = {
            "id": run_id, "orchestration_id": oid, "name": o.get("name"),
            "status": status, "started_at": started, "finished_at": _now(),
            "actor": actor, "context": context, "steps": steps,
            "outputs": outputs, "errors": errors,
            "skill_count": len({s["skill"] for s in steps}),
            "boundary": "编排执行可审计技能；写操作仍受角色/法制/人类闸门约束。",
        }
        if self.store:
            self.store.save_orchestration_run(run)
        return run

    def _run_node(self, node: dict, outputs: dict, context: dict, actor: str) -> dict:
        skill = self.skills.get(node.get("skill", ""))
        if not skill:
            return {"node": node["id"], "skill": node.get("skill"), "status": "error", "error": "skill disabled or missing"}
        inputs = _resolve(node.get("inputs") or {}, outputs, context)
        # Common convenience: if a skill needs incident_id, derive it from
        # context or the highest-ranked threat output.
        if isinstance(inputs, dict) and "incident_id" in skill.get("inputs", {}) and not inputs.get("incident_id"):
            cand = context.get("incident_id")
            if not cand:
                threats = outputs.get("threats") or {}
                items = threats.get("items") or []
                cand = items[0].get("id") if items else None
            inputs["incident_id"] = cand
        res = self.executor.execute(skill, inputs, actor, context)
        return {"node": node["id"], "agent": node.get("agent"), "skill": skill["id"],
                "status": res["status"], "inputs": inputs, "output": res.get("output"),
                "error": res.get("error"), "duration_ms": res.get("duration_ms", 0)}


class AgentLayer:
    layer = "agent"

    def __init__(self, ontology, data, store=None):
        self.ontology = ontology
        self.data = data
        self.store = store
        self.registry = AgentRegistry()
        self._apply_overrides()
        self.skills = SkillRegistry(ontology, data, store)
        self.executor = SkillExecutor(ontology, data, store)
        self.orchestrator = Orchestrator(self.skills, self.executor, store)

    def _apply_overrides(self):
        try:
            data = json.loads(AGENT_OVERRIDES.read_text(encoding="utf-8"))
        except Exception:
            return
        for agent in self.registry.agents:
            ov = data.get(agent["id"]) or {}
            if ov.get("provider") in self.registry.providers:
                agent["provider"] = ov["provider"]
            if ov.get("model"):
                agent["model"] = ov["model"]
        self.registry.status = self.registry._status()

    def agents(self) -> list[dict]:
        status = self.registry.status
        by_agent = {}
        for s in self.skills.describe():
            by_agent.setdefault(s.get("agent"), []).append(s["id"])
        out = []
        for a in status["agents"]:
            out.append({**a, "skills": by_agent.get(a["id"], []),
                        "capabilities": sorted({self.skills.skills[x].get("capability") for x in by_agent.get(a["id"], []) if x in self.skills.skills})})
        return out

    def skills_list(self) -> list[dict]:
        return self.skills.describe()

    def orchestrations(self) -> list[dict]:
        return self.orchestrator.list()

    def run(self, orchestration_id: str, context: dict | None = None, actor: str = "observer") -> dict:
        return self.orchestrator.run(orchestration_id, context, actor)

    def runs(self, limit: int = 30) -> list[dict]:
        if self.store:
            return self.store.list_orchestration_runs(limit)
        return []

    def get_run(self, run_id: str) -> dict | None:
        return self.store.get_orchestration_run(run_id) if self.store else None

    def configure_agent(self, agent_id: str, provider: str, model: str | None, actor: str) -> dict:
        if actor != "commander":
            raise PermissionError("only commander can configure agents")
        if provider not in self.registry.providers:
            raise ValueError("unknown provider")
        a = next((x for x in self.registry.agents if x["id"] == agent_id), None)
        if not a:
            raise KeyError("agent not found")
        a["provider"] = provider
        if model:
            a["model"] = model
        self.registry.status = self.registry._status()
        data = {}
        try:
            data = json.loads(AGENT_OVERRIDES.read_text(encoding="utf-8"))
        except Exception:
            pass
        data[agent_id] = {"provider": provider, "model": a.get("model")}
        AGENT_OVERRIDES.parent.mkdir(parents=True, exist_ok=True)
        AGENT_OVERRIDES.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if self.store:
            self.store.audit(actor, "agent.configure", "agent", agent_id, data[agent_id])
        return self.registry.agent(agent_id)

    def status(self) -> dict:
        return {
            "layer": self.layer,
            "agents": len(self.registry.agents),
            "skills": len(self.skills.describe()),
            "orchestrations": len(self.orchestrations()),
            "runs": len(self.runs(100)),
            "llm_available": self.registry.status.get("llm_available"),
            "providers": self.registry.status.get("providers"),
            "engine": "DAG + parallel ready nodes + role gates",
        }
