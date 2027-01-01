"""Versioned additive SQLite schema, independent connections and transactions."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > 1:
                raise RuntimeError('Base de datos de versión posterior; no se degradará')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, title TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, role TEXT NOT NULL, content TEXT NOT NULL, created TEXT NOT NULL, status TEXT NOT NULL, model TEXT);
                CREATE INDEX IF NOT EXISTS messages_conversation ON messages(conversation_id, created);
                CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS providers(id TEXT PRIMARY KEY, status TEXT NOT NULL, checked TEXT);
                CREATE TABLE IF NOT EXISTS memory(key TEXT PRIMARY KEY, value TEXT NOT NULL, updated TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY, name TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, device_id TEXT REFERENCES devices(id), expires TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS actions(id TEXT PRIMARY KEY, kind TEXT NOT NULL, detail TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audio_metadata(id TEXT PRIMARY KEY, kind TEXT NOT NULL, duration REAL, created TEXT NOT NULL);
                PRAGMA user_version=1;
            ''')
    def recover_interrupted(self):
        # Only server startup recovers a crash. Diagnostics must not mutate
        # the state of requests belonging to an already running instance.
        with self.connect() as db:
            db.execute("UPDATE messages SET status='interrupted' WHERE status='generating'")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    def setting(self, key, default):
        with self.connect() as db:
            row = db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row[0])
        except (ValueError, TypeError):
            raise RuntimeError('Configuración dañada: restaurar copia antes de guardar') from None

    def save_setting(self, key, value):
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)', (key, json.dumps(value)))

    def conversations(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT * FROM conversations ORDER BY updated DESC')]

    def history(self, cid):
        with self.connect() as db:
            if not db.execute('SELECT 1 FROM conversations WHERE id=?', (cid,)).fetchone():
                raise KeyError(cid)
            return [dict(r) for r in db.execute('SELECT * FROM messages WHERE conversation_id=? ORDER BY created, rowid', (cid,))]

    def new(self, text):
        cid = str(uuid4())
        with self.connect() as db:
            db.execute('INSERT INTO conversations VALUES(?,?,?,?)', (cid, text[:70], now(), now()))
        return cid

    def message(self, cid, role, text, status='complete', model=None):
        mid = str(uuid4())
        with self.connect() as db:
            db.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?)', (mid, cid, role, text, now(), status, model))
            db.execute('UPDATE conversations SET updated=? WHERE id=?', (now(), cid))
        return mid

    def update_message(self, mid, text, status):
        with self.connect() as db:
            db.execute('UPDATE messages SET content=?,status=? WHERE id=?', (text, status, mid))

    def audit(self, kind, detail, status):
        with self.connect() as db:
            db.execute('INSERT INTO actions VALUES(?,?,?,?,?)', (str(uuid4()), kind, json.dumps(detail), status, now()))
