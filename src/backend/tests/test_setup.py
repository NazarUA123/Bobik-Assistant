# src/backend/tests/test_setup.py
from fastapi.testclient import TestClient
import src.backend.main as main

client = TestClient(main.app)


def test_setup_endpoint(monkeypatch):
    monkeypatch.setattr(main, '_active_provider', None)
    monkeypatch.setattr(main, '_providers_registry', {})
    resp = client.get("/api/setup")
    assert resp.status_code == 200
    data = resp.json()
    assert "python_version" in data
    assert "providers" in data
    assert isinstance(data["providers"], list)
    assert data['providers'] == []
