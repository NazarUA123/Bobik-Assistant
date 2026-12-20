# src/backend/tests/test_reset.py
import pytest
from fastapi.testclient import TestClient
import src.backend.main as main

client = TestClient(main.app)


def test_reset_chat():
    # Simulate reset with dummy session id
    resp = client.post("/chat/reset", json={"session_id": "test123"})
    assert resp.status_code == 200
    assert resp.json() == {"status": "reset"}

