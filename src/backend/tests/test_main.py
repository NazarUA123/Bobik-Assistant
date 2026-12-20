# src/backend/tests/test_main.py
"""Pruebas básicas para el backend de BOBIK."""

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Añadimos el path del proyecto para poder importar
import sys
sys.path.append(str(Path(__file__).resolve().parents[2]))

from src.backend.main import app

client = TestClient(app)

@pytest.fixture
def env_setup(monkeypatch):
    # Mock de variables de entorno
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "gpt-oss-20b")
    monkeypatch.setenv("GPU_SELECTION", "0")


def test_health(env_setup):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

# La prueba de chat requiere que Ollama esté corriendo, por eso
# la marcamos como `xfail` si no está disponible.
@ pytest.mark.xfail(reason="Ollama no disponible en el entorno de test")
def test_chat(env_setup):
    payload = {"messages": [{"role": "user", "content": "Hola"}]}
    resp = client.post("/chat", json=payload, stream=True)
    assert resp.status_code == 200
    # Chequeamos que recibimos datos de tipo text/event-stream
    assert resp.headers["content-type"] == "text/event-stream"
    # Leemos el primer evento
    events = []
    for line in resp.iter_lines():
        if line:
            events.append(line)
        if len(events) >= 3:
            break
    assert len(events) >= 3

