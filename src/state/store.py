"""Persistent state store (SQLite)."""
from __future__ import annotations
import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Optional

from config.settings import DB_PATH


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(str(DB_PATH))
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    plan TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    provider TEXT,
    runtime_info TEXT,
    checkpoint TEXT,
    result TEXT,
    error TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    max_retries INTEGER NOT NULL DEFAULT 3,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    expires_at REAL
);
CREATE TABLE IF NOT EXISTS checkpoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    data TEXT NOT NULL,
    created_at REAL NOT NULL,
    FOREIGN KEY (task_id) REFERENCES tasks(id)
);
CREATE TABLE IF NOT EXISTS resource_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    amount REAL NOT NULL,
    unit TEXT NOT NULL,
    recorded_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS quota (
    provider TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    limit_val REAL NOT NULL,
    used REAL NOT NULL DEFAULT 0,
    reset_at REAL,
    PRIMARY KEY (provider, resource_type)
);
"""


def init_db() -> None:
    with _conn() as c:
        c.executescript(SCHEMA)


def _now() -> float:
    return time.time()


def create_task(task_id: str, description: str, max_retries: int = 3) -> dict:
    init_db()
    now = _now()
    with _conn() as c:
        c.execute(
            "INSERT INTO tasks (id,description,status,max_retries,created_at,updated_at) VALUES (?,?,?,?,?,?)",
            (task_id, description, "queued", max_retries, now, now),
        )
    return get_task(task_id)


def get_task(task_id: str) -> Optional[dict]:
    init_db()
    with _conn() as c:
        row = c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    for k in ("plan", "runtime_info", "checkpoint", "result"):
        if d.get(k):
            try:
                d[k] = json.loads(d[k])
            except Exception:
                pass
    return d


def update_task(task_id: str, **fields: Any) -> Optional[dict]:
    init_db()
    allowed = {"description", "plan", "status", "provider", "runtime_info",
               "checkpoint", "result", "error", "retry_count", "max_retries", "expires_at"}
    sets = []
    vals = []
    for k, v in fields.items():
        if k not in allowed:
            continue
        if k in ("plan", "runtime_info", "checkpoint", "result") and not isinstance(v, str):
            v = json.dumps(v)
        sets.append(f"{k}=?")
        vals.append(v)
    if not sets:
        return get_task(task_id)
    sets.append("updated_at=?")
    vals.append(_now())
    vals.append(task_id)
    with _conn() as c:
        c.execute(f"UPDATE tasks SET {','.join(sets)} WHERE id=?", vals)
    return get_task(task_id)


def list_tasks(status: Optional[str] = None) -> list[dict]:
    init_db()
    with _conn() as c:
        if status:
            rows = c.execute("SELECT * FROM tasks WHERE status=? ORDER BY created_at", (status,)).fetchall()
        else:
            rows = c.execute("SELECT * FROM tasks ORDER BY created_at").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        for k in ("plan", "runtime_info", "checkpoint", "result"):
            if d.get(k):
                try:
                    d[k] = json.loads(d[k])
                except Exception:
                    pass
        out.append(d)
    return out


def add_checkpoint(task_id: str, data: Any) -> int:
    init_db()
    now = _now()
    with _conn() as c:
        cur = c.execute("INSERT INTO checkpoints (task_id,data,created_at) VALUES (?,?,?)",
                        (task_id, json.dumps(data), now))
        cid = cur.lastrowid
    update_task(task_id, checkpoint=data)
    return cid


def latest_checkpoint(task_id: str) -> Optional[dict]:
    init_db()
    with _conn() as c:
        row = c.execute("SELECT data FROM checkpoints WHERE task_id=? ORDER BY id DESC LIMIT 1",
                        (task_id,)).fetchone()
    if not row:
        return None
    return json.loads(row["data"])


def record_usage(provider: str, resource_type: str, amount: float, unit: str) -> None:
    init_db()
    with _conn() as c:
        c.execute("INSERT INTO resource_usage (provider,resource_type,amount,unit,recorded_at) VALUES (?,?,?,?,?)",
                  (provider, resource_type, amount, unit, _now()))


def set_quota(provider: str, resource_type: str, limit_val: float, used: float = 0, reset_at: Optional[float] = None) -> None:
    init_db()
    with _conn() as c:
        c.execute("""INSERT INTO quota (provider,resource_type,limit_val,used,reset_at) VALUES (?,?,?,?,?)
                     ON CONFLICT(provider,resource_type) DO UPDATE SET limit_val=excluded.limit_val,
                     used=excluded.used, reset_at=excluded.reset_at""",
                  (provider, resource_type, limit_val, used, reset_at))


def get_quota(provider: str, resource_type: str) -> Optional[dict]:
    init_db()
    with _conn() as c:
        row = c.execute("SELECT * FROM quota WHERE provider=? AND resource_type=?", (provider, resource_type)).fetchone()
    return dict(row) if row else None


def increment_usage_quota(provider: str, resource_type: str, amount: float) -> None:
    init_db()
    with _conn() as c:
        c.execute("UPDATE quota SET used=used+? WHERE provider=? AND resource_type=?", (amount, provider, resource_type))


def delete_task(task_id: str) -> bool:
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM checkpoints WHERE task_id=?", (task_id,))
        cur = c.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        return cur.rowcount > 0
