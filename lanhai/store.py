"""SQLite persistence for plans, ingest runs and a SHA-256 hash-chain audit log."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import CST, DB_PATH


def _canon(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Store:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or DB_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS plans (
                    id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'draft',
                    version INTEGER NOT NULL DEFAULT 1,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    created_by TEXT NOT NULL,
                    approved_by TEXT,
                    approved_at TEXT,
                    decision_note TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_plans_incident ON plans(incident_id);
                CREATE TABLE IF NOT EXISTS audit (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    object_type TEXT NOT NULL,
                    object_id TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    hash TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    user_input TEXT NOT NULL,
                    incident_id TEXT,
                    plan_id TEXT,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    created_by TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_tasks_created ON tasks(created_at);
                CREATE TABLE IF NOT EXISTS orchestration_runs (
                    id TEXT PRIMARY KEY,
                    orchestration_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_orch_runs_created ON orchestration_runs(created_at);
                CREATE TABLE IF NOT EXISTS ingest_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    hash TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    # ------------------------------------------------------------------- plans
    def save_plan(self, plan: dict, actor: str) -> dict:
        now = datetime.now(CST).isoformat(timespec="seconds")
        with self._conn() as conn:
            row = conn.execute("SELECT version FROM plans WHERE id=?", (plan["id"],)).fetchone()
            version = (row["version"] + 1) if row else 1
            plan = {**plan, "version": version, "updated_at": now}
            conn.execute(
                """INSERT INTO plans(id, incident_id, status, version, payload, created_at, updated_at, created_by)
                   VALUES(?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET
                     status=excluded.status, version=excluded.version, payload=excluded.payload,
                     updated_at=excluded.updated_at""",
                (plan["id"], plan["incident_id"], plan.get("status", "draft"), version,
                 _canon(plan), plan.get("created_at", now), now, actor),
            )
        self.audit(actor, "plan.save", "plan", plan["id"], {"incident": plan["incident_id"], "version": version})
        return plan

    def get_plan(self, plan_id: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()
        if not row:
            return None
        plan = json.loads(row["payload"])
        plan.update({
            "status": row["status"], "version": row["version"],
            "approved_by": row["approved_by"], "approved_at": row["approved_at"],
            "decision_note": row["decision_note"],
        })
        return plan

    def list_plans(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, incident_id, status, version, created_at, updated_at, created_by, approved_by, approved_at FROM plans ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def approve_plan(self, plan_id: str, actor: str, decision: str, note: str) -> dict | None:
        if decision not in ("approved", "rejected"):
            raise ValueError("decision must be approved or rejected")
        now = datetime.now(CST).isoformat(timespec="seconds")
        with self._conn() as conn:
            row = conn.execute("SELECT payload FROM plans WHERE id=?", (plan_id,)).fetchone()
            if not row:
                return None
            plan = json.loads(row["payload"])
            plan["status"] = decision
            plan["approved_by"] = actor
            plan["approved_at"] = now
            plan["decision_note"] = note
            plan["updated_at"] = now
            conn.execute(
                "UPDATE plans SET status=?, approved_by=?, approved_at=?, decision_note=?, payload=?, updated_at=? WHERE id=?",
                (decision, actor, now, note, _canon(plan), now, plan_id),
            )
        self.audit(actor, "plan." + decision, "plan", plan_id, {"note": note})
        return self.get_plan(plan_id)

    # ------------------------------------------------------------------- tasks
    def save_task(self, task: dict, actor: str) -> dict:
        now = datetime.now(CST).isoformat(timespec="seconds")
        payload = _canon(task)
        with self._conn() as conn:
            conn.execute(
                """INSERT INTO tasks(id, status, user_input, incident_id, plan_id, payload, created_at, updated_at, created_by)
                   VALUES(?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET status=excluded.status, payload=excluded.payload, updated_at=excluded.updated_at""",
                (task["id"], task.get("status", "completed"), task.get("user_input", ""),
                 task.get("incident_id"), task.get("plan_id"), payload,
                 task.get("created_at", now), now, actor),
            )
        self.audit(actor, "task.run", "task", task["id"], {
            "incident_id": task.get("incident_id"), "plan_id": task.get("plan_id"),
            "agents": len(task.get("agents", [])), "redteam": len(task.get("redteam", [])),
        })
        return task

    def get_task(self, task_id: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute("SELECT payload FROM tasks WHERE id=?", (task_id,)).fetchone()
        return json.loads(row["payload"]) if row else None

    def list_tasks(self, limit: int = 30) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, status, user_input, incident_id, plan_id, created_at, updated_at, created_by FROM tasks ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------ orchestration runs
    def save_orchestration_run(self, run: dict) -> dict:
        payload = _canon(run)
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO orchestration_runs(id, orchestration_id, status, actor, payload, created_at) VALUES(?,?,?,?,?,?)",
                (run["id"], run["orchestration_id"], run["status"], run["actor"], payload,
                 run.get("started_at") or datetime.now(CST).isoformat(timespec="seconds")),
            )
        self.audit(run.get("actor", "system"), "orchestration.run", "orchestration", run["id"], {
            "orchestration_id": run.get("orchestration_id"), "status": run.get("status"),
            "skills": run.get("skill_count"), "errors": len(run.get("errors", [])),
        })
        return run

    def get_orchestration_run(self, run_id: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute("SELECT payload FROM orchestration_runs WHERE id=?", (run_id,)).fetchone()
        return json.loads(row["payload"]) if row else None

    def list_orchestration_runs(self, limit: int = 30) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, orchestration_id, status, actor, created_at FROM orchestration_runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------- audit
    def _last_hash(self, conn: sqlite3.Connection) -> str:
        row = conn.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
        return row["hash"] if row else "GENESIS"

    def audit(self, actor: str, action: str, object_type: str, object_id: str, detail: dict) -> dict:
        now = datetime.now(CST).isoformat(timespec="seconds")
        detail_json = _canon(detail)
        with self._conn() as conn:
            prev = self._last_hash(conn)
            body = _canon({"ts": now, "actor": actor, "action": action, "object_type": object_type,
                           "object_id": object_id, "detail": detail_json, "prev_hash": prev})
            digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
            conn.execute(
                "INSERT INTO audit(ts, actor, action, object_type, object_id, detail, prev_hash, hash) VALUES(?,?,?,?,?,?,?,?)",
                (now, actor, action, object_type, object_id, detail_json, prev, digest),
            )
            seq = conn.execute("SELECT last_insert_rowid() AS s").fetchone()["s"]
        return {"seq": seq, "ts": now, "hash": digest, "prev_hash": prev}

    def list_audit(self, limit: int = 80) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT seq, ts, actor, action, object_type, object_id, prev_hash, hash FROM audit ORDER BY seq DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def verify_audit(self) -> dict:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM audit ORDER BY seq ASC").fetchall()
        prev = "GENESIS"
        for row in rows:
            body = _canon({"ts": row["ts"], "actor": row["actor"], "action": row["action"],
                           "object_type": row["object_type"], "object_id": row["object_id"],
                           "detail": row["detail"], "prev_hash": prev})
            digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
            if row["prev_hash"] != prev or row["hash"] != digest:
                return {"ok": False, "broken_at": row["seq"], "entries": len(rows)}
            prev = row["hash"]
        return {"ok": True, "entries": len(rows), "head": prev}

    # ------------------------------------------------------------------ ingest
    def add_ingest(self, source_id: str, status: str, detail: dict) -> dict:
        now = datetime.now(CST).isoformat(timespec="seconds")
        payload = _canon(detail)
        digest = hashlib.sha256((source_id + now + payload).encode("utf-8")).hexdigest()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO ingest_runs(ts, source_id, status, detail, hash) VALUES(?,?,?,?,?)",
                (now, source_id, status, payload, digest),
            )
            rid = conn.execute("SELECT last_insert_rowid() AS s").fetchone()["s"]
        self.audit("system", "ingest." + status, "source", source_id, {"run": rid, "detail": detail})
        return {"id": rid, "ts": now, "source_id": source_id, "status": status, "hash": digest}

    def list_ingest(self, limit: int = 30) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, ts, source_id, status, detail, hash FROM ingest_runs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["detail"] = json.loads(d["detail"])
            except Exception:
                pass
            out.append(d)
        return out

    def counts(self) -> dict:
        with self._conn() as conn:
            plans = conn.execute("SELECT COUNT(*) AS n FROM plans").fetchone()["n"]
            approved = conn.execute("SELECT COUNT(*) AS n FROM plans WHERE status='approved'").fetchone()["n"]
            audit = conn.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"]
            ingest = conn.execute("SELECT COUNT(*) AS n FROM ingest_runs").fetchone()["n"]
            tasks = conn.execute("SELECT COUNT(*) AS n FROM tasks").fetchone()["n"]
        return {"plans": plans, "approved": approved, "audit": audit, "ingest": ingest, "tasks": tasks}
