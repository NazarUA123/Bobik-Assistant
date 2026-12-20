# src/backend/tests/test_setup.py
from fastapi.testclient import TestClient
import src.backend.main as main

client = TestClient(main.app)


def test_setup_endpoint():
    resp = client.get("/setup")
    assert resp.status_code == 200
    data = resp.json()
    assert "python_version" in data
    assert "providers" in data
    assert isinstance(data["providers"], list)
    # Debe haber al menos el proveedor Ollama por defecto
    assert len(data["providers"]) >= 1
