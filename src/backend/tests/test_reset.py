# src/backend/tests/test_reset.py
import pytest
from fastapi.testclient import TestClient
import src.backend.main as main

client = TestClient(main.app)


def test_reset_chat(chat_db):
    main.add_chat_message('test123', 'user', 'A')
    main.add_chat_message('other', 'user', 'B')
    resp = client.post("/api/chat/reset", json={"session_id": "test123"})
    assert main.get_chat_history('test123') == []
    assert len(main.get_chat_history('other')) == 1
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "reset"
    assert data["session_id"] == "test123"
