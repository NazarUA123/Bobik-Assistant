# src/backend/tests/conftest.py
"""Pruebas locales sin leer la configuración ni el historial del usuario."""

import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import pytest

# tests/ -> backend/ -> src/ -> BOBIK/
ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def pytest_configure(config):
    # main carga configuración y storage abre SQLite durante la recolección,
    # antes de que pytest pueda aplicar las fixtures por prueba.
    data = TemporaryDirectory(prefix='bobik-tests-')
    config.add_cleanup(data.cleanup)
    with pytest.MonkeyPatch.context() as patch:
        for var in ('APPDATA', 'XDG_DATA_HOME'):
            patch.setenv(var, data.name)
        for var in ('BIND_ADDRESS', 'BIND_PORT', 'OLLAMA_URL', 'OLLAMA_MODEL', 'GPU_SELECTION'):
            patch.delenv(var, raising=False)
        patch.setattr('dotenv.load_dotenv', lambda **kwargs: False)
        connect = sqlite3.connect
        patch.setattr(sqlite3, 'connect', lambda path, **kw: connect(':memory:', **kw))
        from src.backend import config as backend_config, secure_config, storage  # noqa: F401
        patch.setitem(sys.modules, 'vosk', None)
        from src.backend.voice import stt  # noqa: F401


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def reject(*args, **kwargs):
        pytest.fail('Petición HTTP sin doble de prueba')

    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', reject)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, 'handle_async_request', reject)


@pytest.fixture(autouse=True)
def chat_db(monkeypatch):
    from src.backend import storage
    db = sqlite3.connect(':memory:', check_same_thread=False)
    for (schema,) in storage.conn.execute("SELECT sql FROM sqlite_master WHERE name IN ('chat_history', 'memory')"):
        db.execute(schema)
    monkeypatch.setattr(storage, 'conn', db)
    monkeypatch.setattr(storage, 'cur', db.cursor())
    yield db
    db.close()
