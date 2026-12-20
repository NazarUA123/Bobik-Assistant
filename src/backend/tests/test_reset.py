# src/backend/tests/test_reset.py
import pytest
from fastapi.testclient import TestClient
import src.backend.main as main

client = TestClient(main.app)


def test_reset_chat():
    resp = client.post("/chat/reset", json={"session_id": "test123"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "reset"
    assert data["session_id"] == "test123"
