# src/backend/storage.py
"""Persistencia SQLite para historial y memoria."""

import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).resolve().parent.parent / "bo_bik.db"
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
cur = conn.cursor()

cur.execute(
    """
    CREATE TABLE IF NOT EXISTS chat_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT,
        role TEXT,
        content TEXT,
        timestamp TEXT
    );
    """
)
cur.execute(
    """
    CREATE TABLE IF NOT EXISTS memory (
        key TEXT PRIMARY KEY,
        value TEXT,
        timestamp TEXT
    );
    """
)
conn.commit()


def add_chat_message(session_id: str, role: str, content: str):
    ts = datetime.utcnow().isoformat()
    cur.execute(
        "INSERT INTO chat_history (session_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
        (session_id, role, content, ts),
    )
    conn.commit()


def get_chat_history(session_id: str):
    cur.execute(
        "SELECT id, session_id, role, content, timestamp FROM chat_history WHERE session_id = ? ORDER BY id",
        (session_id,),
    )
    return cur.fetchall()


def reset_chat_history(session_id: str):
    with conn:
        conn.execute("DELETE FROM chat_history WHERE session_id = ?", (session_id,))


def set_memory(key: str, value: str):
    ts = datetime.utcnow().isoformat()
    cur.execute(
        "INSERT OR REPLACE INTO memory (key, value, timestamp) VALUES (?, ?, ?)",
        (key, value, ts),
    )
    conn.commit()


def get_memory(key: str) -> str | None:
    cur.execute("SELECT value FROM memory WHERE key = ?", (key,))
    row = cur.fetchone()
    return row[0] if row else None


def list_memory_keys() -> list[str]:
    cur.execute("SELECT key FROM memory ORDER BY key")
    return [row[0] for row in cur.fetchall()]


def delete_memory_key(key: str) -> None:
    cur.execute("DELETE FROM memory WHERE key = ?", (key,))
    conn.commit()


def close_db() -> None:
    try:
        conn.close()
    except Exception:
        pass


import atexit

atexit.register(conn.close)
