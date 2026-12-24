"""Session memory in SQLite: the dataset profile and the chat history, so follow-ups have context."""
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from .. import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, path TEXT NOT NULL, created TEXT NOT NULL,
    profile TEXT, kpis TEXT, overview TEXT, trace TEXT);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL REFERENCES sessions(id),
    role TEXT NOT NULL, content TEXT NOT NULL, data TEXT, created TEXT NOT NULL);
"""
JSON_FIELDS = ("profile", "kpis", "overview", "trace")


@contextmanager
def connect():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(config.DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.executescript(SCHEMA)
        with db:  # commits on success
            yield db
    finally:
        db.close()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_session(name: str, path: str, session_id: str | None = None) -> str:
    sid = session_id or uuid.uuid4().hex
    with connect() as db:
        db.execute("INSERT INTO sessions (id, name, path, created) VALUES (?, ?, ?, ?)", (sid, name, path, now()))
    return sid


def get_session(sid: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
    if not row:
        return None
    return dict(row) | {k: json.loads(row[k]) if row[k] else None for k in JSON_FIELDS}


def update_session(sid: str, **fields) -> None:
    assert set(fields) <= set(JSON_FIELDS)  # column names are never user input
    with connect() as db:
        db.execute(f"UPDATE sessions SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?",
                   (*[json.dumps(v) for v in fields.values()], sid))


def add_message(sid: str, role: str, content: str, data: dict | None = None) -> None:
    with connect() as db:
        db.execute("INSERT INTO messages (session_id, role, content, data, created) VALUES (?, ?, ?, ?, ?)",
                   (sid, role, content, json.dumps(data) if data else None, now()))


def messages(sid: str) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT role, content, data FROM messages WHERE session_id = ? ORDER BY id", (sid,)).fetchall()
    return [{"role": r["role"], "content": r["content"], **(json.loads(r["data"]) if r["data"] else {})} for r in rows]
