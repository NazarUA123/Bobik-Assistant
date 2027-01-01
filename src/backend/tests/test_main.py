# src/backend/tests/test_main.py
"""Pruebas básicas para el backend de BOBIK."""

import json
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from src.backend import main

client = TestClient(main.app)


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert data['database_ok'] is True


def test_chat(chat_db, monkeypatch):
    provider = Mock()
    provider.chat.side_effect = lambda *a, **kw: iter(['Ho', 'la\n', '¡sí!'])
    monkeypatch.setattr(main, 'get_active_provider', lambda: provider)
    messages = []
    for question in ('Uno', 'Dos'):
        messages.append(dict(role='user', content=question))
        resp = client.post('/api/chat', json={'messages': messages, 'temperature': 0})
        assert resp.status_code == 200
        assert resp.headers['content-type'].startswith('text/event-stream')
        assert ''.join(json.loads(line[6:])['text'] for line in resp.iter_lines() if line) == 'Hola\n¡sí!'
        messages.append(dict(role='assistant', content='Hola\n¡sí!'))
        rows = client.get('/api/chat/history').json()
        assert [dict(role=r['role'], content=r['content']) for r in rows] == messages
        assert provider.chat.call_args.kwargs['temperature'] == 0


@pytest.mark.parametrize('status', [401, 429])
def test_nim_models_preserves_http_error(monkeypatch, status):
    async def respond(self, url, **kwargs):
        return httpx.Response(status, text='Respuesta simulada')

    monkeypatch.setattr(httpx.AsyncClient, 'get', respond)
    resp = client.post('/api/nim/models', json={'endpoint': 'https://nim.invalid', 'api_key': ''})
    assert resp.status_code == status
    assert 'Traceback' not in resp.json()['detail']


@pytest.mark.parametrize('kind', ['ollama', 'anthropic'])
def test_custom_provider_name_roundtrip(monkeypatch, kind):
    config = {}
    monkeypatch.setattr(main, 'load_config', lambda: config.copy())
    monkeypatch.setattr(main, 'save_config', config.update)
    monkeypatch.setattr(main, '_providers_registry', {})
    monkeypatch.setattr(main, '_active_provider', None)
    name = 'local-test'
    resp = client.post('/api/providers', json={'name': name, 'provider_type': kind, 'active': True})
    assert resp.status_code == 200
    assert resp.json()['name'] == name
    listed, = client.get('/api/providers').json()
    assert listed['name'] == name
    assert client.delete('/api/providers/' + listed['name']).status_code == 200
    assert client.get('/api/providers').json() == []
    assert main.get_active_provider() is None
