"""SQLite data layer for LocalForge local metadata."""
import os
import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone

DB_PATH = os.environ.get("LOCALFORGE_DB", "/app/backend/localforge.db")
_lock = threading.Lock()
_conn = None


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return uuid.uuid4().hex


def get_conn():
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL;")
    return _conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, path TEXT, description TEXT,
    framework TEXT, language TEXT, meta TEXT, created_at TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS agent_runs (
    id TEXT PRIMARY KEY, project_id TEXT, request TEXT, mode TEXT, model TEXT,
    status TEXT, report TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS agent_events (
    id TEXT PRIMARY KEY, run_id TEXT, seq INTEGER, type TEXT, title TEXT,
    detail TEXT, status TEXT, ts TEXT
);
CREATE TABLE IF NOT EXISTS memory (
    id TEXT PRIMARY KEY, project_id TEXT, kind TEXT, mkey TEXT, content TEXT,
    meta TEXT, ts TEXT
);
CREATE TABLE IF NOT EXISTS index_chunks (
    id TEXT PRIMARY KEY, project_id TEXT, file_path TEXT, chunk TEXT,
    hash TEXT, ts TEXT
);
CREATE TABLE IF NOT EXISTS benchmark_results (
    id TEXT PRIMARY KEY, model TEXT, task TEXT, latency_ms REAL,
    tokens_per_sec REAL, tokens INTEGER, success INTEGER, ts TEXT
);
CREATE TABLE IF NOT EXISTS checkpoints (
    id TEXT PRIMARY KEY, project_id TEXT, label TEXT, files TEXT, ts TEXT
);
CREATE TABLE IF NOT EXISTS audit_results (
    id TEXT PRIMARY KEY, project_id TEXT, category TEXT, findings TEXT,
    score REAL, ts TEXT
);
CREATE TABLE IF NOT EXISTS router_history (
    id TEXT PRIMARY KEY, task_type TEXT, complexity TEXT, model TEXT,
    success INTEGER, latency_ms REAL, ts TEXT
);
CREATE TABLE IF NOT EXISTS settings (skey TEXT PRIMARY KEY, svalue TEXT);
"""


def init_db():
    with _lock:
        conn = get_conn()
        conn.executescript(SCHEMA)
        conn.commit()


def execute(sql, params=()):
    with _lock:
        conn = get_conn()
        cur = conn.execute(sql, params)
        conn.commit()
        return cur


def query(sql, params=()):
    with _lock:
        conn = get_conn()
        cur = conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def loads(v, default=None):
    if not v:
        return default
    try:
        return json.loads(v)
    except Exception:
        return default


def dumps(v):
    return json.dumps(v, default=str)
